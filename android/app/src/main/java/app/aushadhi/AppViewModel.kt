package app.aushadhi

import android.app.Application
import androidx.core.content.edit
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.SystemClock
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import app.aushadhi.core.Prompt
import app.aushadhi.data.Medicine
import app.aushadhi.data.Medicines
import app.aushadhi.data.ModelStore
import app.aushadhi.engine.EngineState
import app.aushadhi.engine.GenEvent
import app.aushadhi.engine.LlamaEngine
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.CancellationException
import java.io.File
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

enum class Origin { US_LABEL, YOUR_LABEL }

/** What the reader explains: a medicine section (one or more label chunks) or the user's own text. */
data class Source(
    val id: String,           // medicine_id.section, or draft-<n>
    val nameIn: String,       // full name for the prompt (Medicine: line)
    val nameUs: String,
    val title: String,        // display name
    val alias: String?,
    val sectionTitle: String, // Section: line
    val parts: List<String>,  // label text pieces (chunks)
    val origin: Origin,
    val route: String? = null,
    val flags: List<List<String>> = emptyList(),
    val labelDate: String? = null,
)

data class ReqKey(val sourceId: String, val part: Int, val lang: String, val question: String? = null)

sealed class Status {
    data object Queued : Status()
    data class Reading(val startedAt: Long) : Status()
    data object Writing : Status()
    data object Stopping : Status()
    data object Done : Status()
    data object Stopped : Status()
    data class Failed(val message: Int) : Status()
    val active get() = this is Queued || this is Reading || this is Writing || this is Stopping
}

data class Answer(
    val key: ReqKey,
    val status: Status = Status.Queued,
    val text: String = "",
    val promptTokens: Int = 0,
    val reusedTokens: Int = 0,
    val readMillis: Long = 0,
    val tokens: Int = 0,
    val genMillis: Long = 0,
    val firstTokenMillis: Long = -1,
    val fromSummary: Boolean = false,
) {
    val tokensPerSecond: Double get() = if (genMillis > 0) tokens * 1000.0 / genMillis else 0.0
}

sealed class Screen {
    data object Home : Screen()
    data class Sections(val medicineId: String) : Screen()
    data class Reader(val source: Source, val part: Int = 0) : Screen()
    data object About : Screen()
    data object Setup : Screen()
    data object EngineCheck : Screen()
}

enum class HomeTab { Browse, Scan, MyLabel }
enum class ThemeMode { System, Light, Dark }

data class SetupState(val step: Int? = null, val progress: Float? = null, val error: Int? = null)

class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val ctx: Context get() = getApplication()
    private val prefs = app.getSharedPreferences("ui", Context.MODE_PRIVATE)
    val engine = LlamaEngine.get(app)

    // ---------- data ----------
    var medicines by mutableStateOf<List<Medicine>>(emptyList()); private set
    private var systemPrompt = ""
    internal var prepared: PreparedExamples? by mutableStateOf(null); private set

    // ---------- navigation / preferences ----------
    val stack = mutableStateListOf<Screen>(Screen.Home)
    var tab by mutableStateOf(HomeTab.Browse)
    var query by mutableStateOf("")
    var lang by mutableStateOf("en"); private set
    // A separate reading language lets a helper show a result without changing app settings.
    var readingLanguage by mutableStateOf<String?>(null)
    var questionDraft by mutableStateOf("")
    var askOpen by mutableStateOf(false)
    var questionPart by androidx.compose.runtime.mutableIntStateOf(0)
    var questionConfirmed by mutableStateOf(false)
    val history = mutableStateListOf<ReqKey>()
    var sourceTab by mutableStateOf(false)

    fun setLocale(code: String) {
        if (code == lang) return
        val reader = stack.filterIsInstance<Screen.Reader>().lastOrNull()
        if (reader != null && readingLanguage == null && answers.values.any {
                it.key.sourceId == reader.source.id && it.key.lang == lang && it.status.active && it.status != Status.Stopping
            }) readingLanguage = lang
        lang = code
    }
    fun switchPart(index: Int) {
        val reader = screen as? Screen.Reader ?: return
        if (index == reader.part || index !in reader.source.parts.indices) return
        stopAll(reader.source.id)
        replaceTop(reader.copy(part = index))
    }
    var themeMode by mutableStateOf(ThemeMode.valueOf(prefs.getString("theme", "System") ?: "System")); private set
    var largeText by mutableStateOf(prefs.getBoolean("large", false)); private set
    var setup by mutableStateOf(SetupState())
    var modelLabel by mutableStateOf<String?>(null); private set
    var modelAccessLost by mutableStateOf(false); private set

    // ---------- My label draft (kept across tabs, never persisted) ----------
    var draft by mutableStateOf(LabelDraft()); private set
    fun editDraft(text: String) { draft = draft.edited(text = text) }
    fun editName(name: String) { draft = draft.edited(name = name) }
    fun editSection(section: String) { draft = draft.edited(section = section) }
    fun confirmScan(confirmed: Boolean) { draft = draft.copy(checked = confirmed) }

    private fun releasePhoto() {
        val uri = draft.scanUri?.let(Uri::parse) ?: return
        if (uri.scheme != "file") return // Never delete a gallery image.
        val file = File(uri.path ?: return)
        if (file.parentFile == ctx.cacheDir && file.name.startsWith("au-scan-")) file.delete()
    }

    fun clearDraft() {
        releasePhoto()
        draft = LabelDraft()
    }

    override fun onCleared() {
        if (active != null) engine.stop()
        releasePhoto()
        super.onCleared()
    }
    private var draftRevision = 0

    // ---------- generation ----------
    val answers = mutableStateMapOf<ReqKey, Answer>()
    private val queue = linkedMapOf<ReqKey, Pair<String, String>>()
    private var active: ReqKey? = null
    private var discardActive = false
    private var worker: Job? = null

    companion object {
        const val DEFAULT_SECTION = "Label text"
        /** Plain titles from data/FORMAT.md, for the My label section picker. */
        val SECTION_TITLES = listOf(DEFAULT_SECTION, "Uses", "Dosage", "Directions", "Who should not take it", "Do not use",
            "Warnings and precautions", "Warnings", "Boxed warning", "Side effects", "Ask a doctor before use", "Ask a doctor or pharmacist before use",
            "Stop use and ask a doctor", "When using this product", "Pregnancy", "Pregnancy or breast-feeding",
            "Use in children", "Overdose", "Purpose")
        /** The draft has no medicine name: the Medicine: line still needs one. */
        const val NO_NAME = "Not given"
        /** Known bad source label (industrial neomycin raw-material label), excluded until fixed (PLAN.md section 4). */
        private val EXCLUDED = setOf("framycetin")
    }

    init {
        viewModelScope.launch {
            val (meds, sys, examples) = withContext(Dispatchers.IO) {
                val examples = ctx.assets.open("prepared.json").bufferedReader().use { PreparedExamples(it.readText()) }
                Triple(Medicines.load(ctx).filter { it.id !in EXCLUDED }, Medicines.systemPrompt(ctx), examples)
            }
            prepared = examples
            medicines = meds
            systemPrompt = sys
            autoLoadModel()
        }
    }

    // ---------- preferences ----------
    fun chooseTheme(mode: ThemeMode) { themeMode = mode; prefs.edit { putString("theme", mode.name) } }
    fun toggleLarge() { largeText = !largeText; prefs.edit { putBoolean("large", largeText) } }

    // ---------- navigation ----------
    val screen: Screen get() = stack.last()
    fun push(s: Screen) { stack.add(s) }
    fun back(): Boolean {
        if (stack.size <= 1) return false
        val leaving = stack.removeAt(stack.size - 1)
        if (leaving is Screen.Reader) {
            stopSource(leaving.source.id)
            readingLanguage = null
            questionDraft = ""
            questionConfirmed = false
            history.clear()
            askOpen = false
            sourceTab = false
        }
        return true
    }
    fun replaceTop(s: Screen) { stack[stack.size - 1] = s }

    fun openMedicine(m: Medicine) = push(Screen.Sections(m.id))
    fun medicine(id: String) = medicines.firstOrNull { it.id == id }

    fun sourceFor(m: Medicine, sectionKey: String): Source {
        val s = m.sections.first { it.key == sectionKey }
        val (_, alias) = displayName(m)
        return Source("${m.id}.${s.key}", m.nameIn, m.nameUs, m.nameIn, alias, s.title, s.chunks, Origin.US_LABEL, m.route, s.flags, m.labelDate)
    }

    // ---------- model setup ----------
    private suspend fun autoLoadModel() {
        try {
            val uri = withContext(Dispatchers.IO) { ModelStore.savedUri(ctx) }
            if (uri != null) {
                val known = withContext(Dispatchers.IO) { ModelStore.bySize(ModelStore.size(ctx, uri)) }
                if (known != null) {
                    modelLabel = known.label
                    loadEngine(uri)
                    pump()
                    return
                }
            }
            modelAccessLost = prefs.contains("model_uri")
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            modelAccessLost = true
        }
        if (stack.none { it is Screen.Setup }) push(Screen.Setup)
    }

    private suspend fun loadEngine(uri: Uri) {
        engine.load(ctx, uri, Prompt.prefix(systemPrompt), threads = 4)
        when (val state = engine.state.value) {
            is EngineState.Ready -> {
                setup = SetupState()
                stack.removeAll { it is Screen.Setup }
            }
            is EngineState.Failed -> {
                setup = SetupState(error = R.string.model_failed)
                if (stack.none { it is Screen.Setup }) push(Screen.Setup)
            }
            else -> setup = SetupState(error = R.string.busy_model)
        }
    }

    fun onModelPicked(uri: Uri) = viewModelScope.launch {
        if (setup.step != null || engine.state.value is EngineState.Loading) return@launch
        if (engine.state.value is EngineState.Busy) {
            setup = SetupState(error = R.string.busy_model)
            return@launch
        }
        try {
            setup = SetupState(step = R.string.checking)
            val known = withContext(Dispatchers.IO) { ModelStore.bySize(ModelStore.size(ctx, uri)) }
            if (known == null) {
                setup = SetupState(error = R.string.wrong_file)
                return@launch
            }
            setup = SetupState(step = R.string.verifying, progress = 0f)
            val sha = withContext(Dispatchers.IO) {
                ModelStore.sha256(ctx, uri, known.size) { p ->
                    viewModelScope.launch { if (setup.progress != null) setup = setup.copy(progress = p) }
                }
            }
            if (sha != known.sha256) {
                setup = SetupState(error = R.string.wrong_file)
                return@launch
            }
            withContext(Dispatchers.IO) {
                ctx.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            setup = SetupState(step = R.string.preparing)
            loadEngine(uri)
            if (engine.state.value is EngineState.Ready) {
                ModelStore.save(ctx, uri, known)
                prefs.edit { putString("model_uri", uri.toString()) }
                modelLabel = known.label
                modelAccessLost = false
                pump()
            }
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            setup = SetupState(error = R.string.file_error)
        }
    }

    // ---------- generation ----------
    fun promptFor(src: Source, key: ReqKey): String =
        Prompt.chat(systemPrompt, Prompt.userMessage(src.nameIn, src.nameUs, src.sectionTitle, src.parts[key.part], key.lang, key.question))

    /** Ask for an answer; reuses a finished or running one for the same key. */
    fun request(src: Source, key: ReqKey) {
        val cur = answers[key]
        if (cur != null && (cur.status.active || cur.status == Status.Done)) return
        prepared?.answer(src, key)?.let {
            answers[key] = it
            return
        }
        queue[key] = promptFor(src, key) to src.parts[key.part]
        answers[key] = Answer(key)
        pump()
    }

    fun retry(src: Source, key: ReqKey) { answers.remove(key); request(src, key) }

    fun stop(key: ReqKey) {
        if (active == key && !discardActive) {
            answers[key]?.let { answers[key] = it.copy(status = Status.Stopping) }
            engine.stop()
        } else if (queue.remove(key) != null) {
            answers[key]?.let { answers[key] = it.copy(status = Status.Stopped) }
        }
    }

    fun stopAll(sourceId: String) {
        queue.keys.filter { it.sourceId == sourceId }.forEach(::stop)
        active?.takeIf { it.sourceId == sourceId && !discardActive }?.let(::stop)
    }

    /** Discard late events even when a new request has the same key. */
    fun stopSource(sourceId: String) {
        queue.keys.removeAll { it.sourceId == sourceId }
        if (active?.sourceId == sourceId) {
            discardActive = true
            engine.stop()
        }
        answers.keys.toList().filter { it.sourceId == sourceId }.forEach { k ->
            if (k.question != null || sourceId.startsWith("draft-") || answers[k]?.status != Status.Done)
                answers.remove(k)
        }
        // Retain only a small number of completed public label explanations.
        answers.keys.toList().filter { answers[it]?.status == Status.Done }.drop(12).forEach { answers.remove(it) }
    }

    private fun pump() {
        if (worker?.isActive == true || engine.state.value !is EngineState.Ready) return
        worker = viewModelScope.launch {
            while (queue.isNotEmpty() && engine.state.value is EngineState.Ready) {
                val key = queue.keys.firstOrNull { it.question != null } ?: queue.keys.first()
                val (prompt, passage) = queue.remove(key) ?: continue
                active = key
                discardActive = false
                try { run(key, prompt, passage) } finally { active = null }
            }
        }
    }

    private suspend fun run(key: ReqKey, prompt: String, passage: String) {
        val started = SystemClock.elapsedRealtime()
        answers[key] = Answer(key, Status.Reading(started))
        val text = StringBuilder()
        try {
            engine.generate(prompt).collect { e ->
                if (discardActive) return@collect
                val a = answers[key] ?: return@collect
                when (e) {
                    is GenEvent.PromptRead -> answers[key] = a.copy(
                        status = if (a.status == Status.Stopping) a.status else Status.Writing,
                        promptTokens = e.promptTokens, reusedTokens = e.reusedTokens, readMillis = e.millis)
                    is GenEvent.Text -> {
                        text.append(e.text)
                        answers[key] = a.copy(tokens = e.tokens, genMillis = e.millis,
                            firstTokenMillis = if (a.firstTokenMillis < 0) SystemClock.elapsedRealtime() - started else a.firstTokenMillis)
                    }
                    is GenEvent.Done -> {
                        val result = formatClosing(key.lang, text.toString())
                        val finish = finishStatus(e.reason, result, a.status == Status.Stopping)
                        val status = if (finish == Status.Done && !passesBasicChecks(passage, key.lang, result, question = key.question != null, asked = key.question.orEmpty()))
                            Status.Failed(R.string.blocked) else finish
                        answers[key] = a.copy(status = status, text = if (status == Status.Done) result else "",
                            tokens = e.generatedTokens, genMillis = e.genMillis)
                    }
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (t: Exception) {
            if (discardActive) return
            val a = answers[key] ?: return
            answers[key] = a.copy(status = Status.Failed(if (t.message?.startsWith("Input too long") == true) R.string.too_long else R.string.failed))
        }
    }

    // ---------- My label ----------
    fun startDraft(): Source? {
        val src = draft.source(++draftRevision) ?: return null
        push(Screen.Reader(src))
        return src
    }

    fun setDraftFromScan(text: String, image: Uri) {
        releasePhoto()
        draft = LabelDraft(text = text, scanUri = image.toString())
        tab = HomeTab.MyLabel
    }
}

/** The title already includes any parenthesized abbreviation. */
fun displayName(m: Medicine): Pair<String, String?> {
    fun norm(s: String) = s.lowercase().replace("+", " and ").replace("-", " ").replace(Regex("\\s+"), " ").trim()
    val us = m.nameUs.takeUnless { norm(m.nameIn).contains(norm(it)) }?.replaceFirstChar { it.uppercase() }
    return m.nameIn to us
}
