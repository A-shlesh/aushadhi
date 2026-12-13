package app.aushadhi.ui

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.runtime.key
import app.aushadhi.passageConfirmed
import app.aushadhi.spokenAnswer
import app.aushadhi.failureSpeech
import app.aushadhi.appendDictation
import app.aushadhi.shouldAutoExplain
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import app.aushadhi.Answer
import app.aushadhi.AppViewModel
import app.aushadhi.Origin
import app.aushadhi.R
import app.aushadhi.ReqKey
import app.aushadhi.Source
import app.aushadhi.Status
import app.aushadhi.engine.EngineState

@Composable
fun ReaderScreen(vm: AppViewModel, src: Source, part: Int, onPart: (Int) -> Unit, onBack: () -> Unit, onChooseModel: () -> Unit) {
    val au = LocalAu.current
    val ui = LocalLanguage.current
    val lang = vm.readingLanguage ?: ui
    val mine = src.origin == Origin.YOUR_LABEL
    val title = if (mine && src.nameIn == AppViewModel.NO_NAME) tr(R.string.own) else src.title
    val section = tr(sectionLabel(src.sectionTitle))
    val engine by vm.engine.state.collectAsState()
    val needsFile = engine is EngineState.NotLoaded || engine is EngineState.Failed
    val key = ReqKey(src.id, part, lang)
    val prepared = remember(key, src, vm.prepared) { vm.prepared?.find(src, key) }
    val automatic = shouldAutoExplain(key, vm.history)
    val pending = vm.answers.values.filter { it.key.sourceId == src.id && it.status.active }
    val busy = pending.isNotEmpty()
    val view = LocalView.current
    val context = LocalContext.current
    val playback = rememberReaderPlayback(src.id)
    val original = vm.sourceTab
    val reading = rememberScrollState()
    val source = rememberScrollState()
    var picking by remember { mutableStateOf(false) }
    var switch by remember { mutableStateOf<Pair<String, Boolean>?>(null) }
    var reveal by remember { mutableIntStateOf(0) }
    val manager = context.getSystemService(android.app.LocaleManager::class.java)

    val questions = vm.history.asReversed().filter { it.sourceId == src.id && it.part == part }
        .distinctBy { it.question }.map { it.copy(lang = lang) }
    var answerPart by rememberSaveable(src.id) { mutableIntStateOf(-1) }
    val showAnswers = !original && questions.isNotEmpty() && answerPart == part
    var titleOverflows by remember(title) { mutableStateOf(false) }
    val audioVisible = !original && !vm.askOpen && !picking && switch == null
    val pendingVoice = playback.pending
    val voiceStatus = pendingVoice?.let { vm.answers[it]?.status }
    LaunchedEffect(audioVisible, key, showAnswers, pendingVoice, voiceStatus) {
        if (!audioVisible || (pendingVoice != null && (pendingVoice.copy(question = null) != key ||
                !showAnswers || voiceStatus == null || voiceStatus == Status.Stopped))) playback.stop()
    }

    fun change(code: String, global: Boolean) {
        if (global) {
            vm.readingLanguage = null
            manager.applicationLocales = android.os.LocaleList.forLanguageTags(code)
        } else vm.readingLanguage = code.takeUnless { it == ui }
    }
    fun choose(code: String, global: Boolean) {
        if (code == lang && !global) return
        if (busy && code != lang) switch = code to global else change(code, global)
    }
    DisposableEffect(busy) {
        view.keepScreenOn = busy
        onDispose { view.keepScreenOn = false }
    }
    LaunchedEffect(key, needsFile, original, automatic, prepared) {
        // Changing part on the source tab never starts hidden work.
        if (automatic && prepared == null && !original && !needsFile && vm.answers[key] == null) vm.request(src, key)
    }
    LaunchedEffect(src.id, part) { reading.scrollTo(0); source.scrollTo(0) }
    LaunchedEffect(reveal) { if (reveal > 0) reading.scrollTo(0) }

    Column(Modifier.fillMaxSize().background(au.surface)) {
        SurfaceToolbar(title, onBack, onOverflow = { titleOverflows = it }) {
            LanguageControl(lang, { choose(it, false) }, label = tr(R.string.read_in))
            val textSize = tr(R.string.larger)
            Box(Modifier.size(48.dp).toggleable(vm.largeText, role = Role.Switch) { vm.toggleLarge() }
                .semantics { contentDescription = textSize }, contentAlignment = Alignment.Center) {
                Text("Aa", style = AuType.appBar.copy(fontFamily = Manrope), color = au.action)
            }
        }
        Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp)) {
            val tabs = listOfNotNull(R.string.explanation, R.string.answers.takeIf { questions.isNotEmpty() }, R.string.original)
            val selectedTab = when {
                original -> R.string.original
                showAnswers -> R.string.answers
                else -> R.string.explanation
            }
            tabs.forEach { id ->
                val current = selectedTab == id
                Column(Modifier.weight(1f).clickable(role = Role.Tab) {
                    if (!current) {
                        playback.stop()
                        vm.sourceTab = id == R.string.original
                        answerPart = if (id == R.string.answers) part else -1
                        reveal++
                    }
                }
                    .semantics { selected = current }, horizontalAlignment = Alignment.CenterHorizontally) {
                    Box(Modifier.heightIn(min = 48.dp), contentAlignment = Alignment.Center) {
                        Text(tr(id), style = AuType.tab, color = if (current) au.action else au.secondary)
                    }
                    Box(Modifier.fillMaxWidth().height(3.dp).background(if (current) au.action else au.surface, RoundedCornerShape(2.dp)))
                }
            }
        }
        Divider()
        Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(if (original) source else reading)
            .padding(horizontal = 18.dp, vertical = 16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (titleOverflows) Text(title, style = AuType.listTitle, color = au.text, modifier = Modifier.semantics { heading() })
            Text(section, style = AuType.appBar, color = au.text, modifier = Modifier.semantics { heading() })
            if (src.parts.size > 1) PartBar(part, src.parts.size, { picking = true }, onPart)
            if (original) {
                val origin = if (mine) tr(R.string.your_text) else tr(R.string.us_excerpt)
                val route = src.route?.let(::routeLabel)?.let { tr(it) }
                Text(listOfNotNull(origin, route).joinToString(" · "), style = AuType.footer, color = au.secondary)
                SelectionContainer {
                    Text(src.parts[part], style = AuType.body("en", vm.largeText), color = au.text)
                }
                Text(tr(if (mine) R.string.own_note else R.string.us_note), style = AuType.footer, color = au.secondary)
                src.labelDate?.let { Text(tr(R.string.source_date) + " · " + it, style = AuType.footer, color = au.secondary) }
            } else {
                if (needsFile && prepared == null) {
                    Text(tr(if (engine is EngineState.Failed) R.string.model_failed else R.string.no_model),
                        style = AuType.bodySmall, color = au.secondary)
                } else {
                    val configuration = androidx.compose.ui.platform.LocalConfiguration.current
                    val contentContext = remember(lang, context, configuration) {
                        val config = android.content.res.Configuration(configuration)
                        config.setLocale(java.util.Locale.forLanguageTag(lang))
                        context.createConfigurationContext(config)
                    }
                    val noteStyle = AuType.footer.copy(fontFamily = AuType.body(lang, false).fontFamily)
                    if (src.flags.getOrNull(part).orEmpty().any { it in setOf("table", "trial_data", "animal_data") })
                        Text(tr(R.string.complex), style = AuType.footer, color = au.caution)
                    if (showAnswers) {
                        var historyOpen by remember(questions.first()) { mutableStateOf(false) }
                        val visible = if (historyOpen) questions else questions.take(1)
                        visible.forEachIndexed { index, q ->
                            key(q) {
                                if (index > 0) Divider()
                                Text(q.question.orEmpty(), style = AuType.medicine, color = au.action,
                                    modifier = Modifier.fillMaxWidth().background(au.field, RoundedCornerShape(12.dp))
                                        .padding(horizontal = 14.dp, vertical = 12.dp))
                                val answer = vm.answers[q]
                                val disclosure = if (answer?.fromSummary == true) R.string.short_prepared else R.string.spoken_caution
                                if (answer?.fromSummary == true)
                                    Text(contentContext.getString(disclosure), style = noteStyle, color = au.secondary)
                                val failure = answer?.status as? Status.Failed
                                if (audioVisible) {
                                    val clip = spokenAnswer(answer, q, contentContext.getString(disclosure))
                                        ?: failureSpeech(answer, q, contentContext.getString(
                                            if (failure?.message == R.string.blocked) R.string.blocked else R.string.reply_failed))
                                    if (clip != null) ListenControl(clip, playback, q)
                                }
                                if (answer != null) AnswerPanel(vm, src, q, engine)
                                else TextButton(onClick = { vm.request(src, q) }) {
                                    Text(tr(R.string.ask_short) + " · " + langLabel(lang), style = AuType.action)
                                }
                            }
                        }
                        if (questions.size > 1) TextButton(onClick = { historyOpen = !historyOpen }) {
                            Text(tr(if (historyOpen) R.string.show_less else R.string.older_questions), style = AuType.meta)
                        }
                    } else if (prepared != null) {
                        key(key) {
                            if (audioVisible) ListenControl(prepared, playback)
                            Text(contentContext.getString(R.string.short_prepared), style = noteStyle, color = au.secondary)
                            SelectionContainer {
                                Text(prepared.text, style = AuType.body(lang, vm.largeText).copy(
                                    localeList = androidx.compose.ui.text.intl.LocaleList(lang)), color = au.text)
                            }
                        }
                    } else if (!automatic && vm.answers[key] == null) {
                        TextButton(onClick = { vm.request(src, key) }) {
                            Text(tr(R.string.explain_part), style = AuType.action)
                        }
                    } else key(key) { AnswerPanel(vm, src, key, engine) }
                    if (showAnswers || prepared == null) {
                        Text(contentContext.getString(R.string.short_caution), style = noteStyle, color = au.caution)
                        if (lang == "kn" || lang == "hi")
                            Text(contentContext.getString(R.string.lang_caution), style = noteStyle, color = au.caution)
                    }
                    if (!mine) Text(tr(R.string.us_note), style = AuType.footer, color = au.secondary)
                }
            }
        }
        Divider()
        Row(Modifier.fillMaxWidth().windowInsetsPadding(WindowInsets.navigationBars).padding(horizontal = 16.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Row(Modifier.weight(1f).heightIn(min = 50.dp).background(au.action, RoundedCornerShape(10.dp))
                .clickable(role = Role.Button) {
                    if (needsFile) onChooseModel() else {
                        if (vm.questionDraft.isBlank()) vm.questionPart = part
                        vm.questionConfirmed = false
                        vm.askOpen = true
                    }
                }.padding(horizontal = 14.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                AuIcon(if (needsFile) R.drawable.au_source else R.drawable.au_ask, null, au.onAction)
                Spacer(Modifier.width(12.dp))
                Text(tr(if (needsFile) R.string.choose_model else R.string.ask), style = AuType.action, color = au.onAction, modifier = Modifier.weight(1f))
            }
            if (busy) TextButton(onClick = { vm.stopAll(src.id) }, enabled = pending.any { it.status != Status.Stopping }) {
                Text(tr(if (pending.size > 1) R.string.stop_all else R.string.stop), style = AuType.action)
            }
        }
    }
    if (picking) PartSheet(src, part, { picking = false }) { picking = false; onPart(it) }
    switch?.let { (code, global) ->
        AlertDialog(onDismissRequest = { switch = null }, title = { Text(tr(R.string.stop_switch), style = AuType.appBar) },
            confirmButton = { TextButton(onClick = {
                vm.stopAll(src.id)
                change(code, global)
                switch = null
            }) { Text(tr(R.string.switch_now)) } },
            dismissButton = { TextButton(onClick = { switch = null }) { Text(tr(R.string.cancel)) } })
    }
    if (vm.askOpen) AskSheet(vm, src, lang, title, busy) { q, speak ->
        if (q.lang != lang) {
            vm.stopAll(src.id)
            change(q.lang, false)
        }
        answerPart = q.part
        playback.pending = q.takeIf { speak }
        if (q.part != part) onPart(q.part)
        vm.history.remove(q)
        vm.history.add(q)
        vm.sourceTab = false
        vm.askOpen = false
        vm.questionDraft = ""
        reveal++
        vm.request(src, q)
    }
}

@Composable
private fun PartBar(part: Int, count: Int, onOpen: () -> Unit, onPart: (Int) -> Unit) {
    val au = LocalAu.current
    Row(Modifier.fillMaxWidth().background(au.field, RoundedCornerShape(10.dp)), verticalAlignment = Alignment.CenterVertically) {
        androidx.compose.material3.IconButton(enabled = part > 0, onClick = { onPart(part - 1) }) {
            AuIcon(R.drawable.au_back, tr(R.string.previous), if (part > 0) au.action else au.divider)
        }
        Row(Modifier.weight(1f).heightIn(min = 48.dp).clickable(role = Role.Button) { onOpen() },
            horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
            Text(tr(R.string.part, part+1, count), style = AuType.meta, color = au.action, modifier = Modifier.weight(1f, false))
            AuIcon(R.drawable.au_expand, tr(R.string.all_parts), au.action, 18.dp)
        }
        androidx.compose.material3.IconButton(enabled = part < count-1, onClick = { onPart(part + 1) }) {
            AuIcon(R.drawable.au_next, tr(R.string.next), if (part < count-1) au.action else au.divider)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun PartSheet(src: Source, current: Int, dismiss: () -> Unit, select: (Int) -> Unit) {
    val au = LocalAu.current
    ModalBottomSheet(onDismissRequest = dismiss, containerColor = au.surface) {
        Text(tr(R.string.all_parts), style = AuType.listTitle, color = au.text, modifier = Modifier.padding(horizontal = 20.dp, vertical = 8.dp))
        LazyColumn(Modifier.fillMaxWidth(), state = androidx.compose.foundation.lazy.rememberLazyListState(current)) {
            itemsIndexed(src.parts) { index, text ->
                Column(Modifier.fillMaxWidth().background(if (current == index) au.field else au.surface)
                    .clickable { select(index) }.semantics { selected = current == index }.padding(18.dp)) {
                    Text(tr(R.string.part, index+1, src.parts.size), style = AuType.meta, color = au.action)
                    Text(text, maxLines = 3, overflow = TextOverflow.Ellipsis, style = AuType.body("en", false), color = au.text)
                }
                Divider()
            }
        }
    }
}

@Composable
private fun AnswerPanel(vm: AppViewModel, src: Source, key: ReqKey, engine: EngineState) {
    val au = LocalAu.current
    val a = vm.answers[key]
    val st = a?.status
    val status = when (st) {
        is Status.Failed -> st.message
        Status.Stopped -> R.string.stopped
        Status.Stopping -> R.string.stopping
        is Status.Reading -> R.string.reading
        Status.Writing -> R.string.writing
        Status.Done -> null
        else -> when {
            engine is EngineState.Loading -> R.string.preparing
            key.question != null -> R.string.queued
            else -> R.string.waiting
        }
    }
    if (status != null) {
        Text(tr(status), color = if (st is Status.Failed) au.error else au.secondary, style = AuType.meta,
            modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        if (st == Status.Stopped || st is Status.Failed) {
            if (status != R.string.blocked && status != R.string.too_long)
                TextButton(onClick = { vm.retry(src, key) }) { Text(tr(R.string.retry), style = AuType.action) }
        } else if (st == Status.Queued && key.question != null) {
            TextButton(onClick = { vm.stop(key) }) { Text(tr(R.string.cancel), style = AuType.action) }
        } else LinearProgressIndicator(Modifier.fillMaxWidth(), color = au.action, trackColor = au.field)
    } else if (a != null) {
        SelectionContainer {
            Text(a.text, style = AuType.body(key.lang, vm.largeText).copy(
                localeList = androidx.compose.ui.text.intl.LocaleList(key.lang)), color = au.text,
                modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun AskSheet(vm: AppViewModel, src: Source, lang: String, title: String, busy: Boolean, send: (ReqKey, Boolean) -> Unit) {
    val au = LocalAu.current
    val part = vm.questionPart
    var picker by remember { mutableStateOf(false) }
    var inputLang by remember(lang) { mutableStateOf(lang) }
    var readAloud by remember { mutableStateOf(false) }
    var readPreferenceSet by remember { mutableStateOf(false) }
    var confirmSwitch by remember { mutableStateOf(false) }
    val mic = rememberDictation(inputLang) { words ->
        vm.questionDraft = appendDictation(vm.questionDraft, words)
        if (!readPreferenceSet) readAloud = true
    }
    fun select(p: Int) { mic.cancel(); vm.questionPart = p; vm.questionConfirmed = false }
    fun submit() { send(ReqKey(src.id, part, inputLang, vm.questionDraft.trim()), readAloud) }
    if (confirmSwitch) AlertDialog(onDismissRequest = { confirmSwitch = false },
        title = { Text(tr(R.string.stop_switch), style = AuType.appBar) },
        confirmButton = { TextButton(onClick = { confirmSwitch = false; submit() }) { Text(tr(R.string.switch_now)) } },
        dismissButton = { TextButton(onClick = { confirmSwitch = false }) { Text(tr(R.string.cancel)) } })
    ModalBottomSheet(onDismissRequest = { vm.askOpen = false }, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        containerColor = au.surface) {
        Column(Modifier.imePadding().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp).padding(bottom = 20.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(title, style = AuType.appBar, color = au.text)
                    Text(tr(sectionLabel(src.sectionTitle)), style = AuType.meta, color = au.secondary)
                }
                androidx.compose.material3.IconButton(onClick = { vm.askOpen = false; vm.questionDraft = "" }) {
                    androidx.compose.material3.Icon(Icons.Default.Close, tr(R.string.cancel), tint = au.secondary)
                }
            }
            if (src.parts.size > 1) {
                PartBar(part, src.parts.size, { mic.cancel(); picker = true }, ::select)
                var expanded by remember(part) { mutableStateOf(false) }
                Text(src.parts[part], maxLines = if (expanded) Int.MAX_VALUE else 3, overflow = TextOverflow.Ellipsis,
                    style = AuType.bodySmall.copy(fontFamily = SourceSans), color = au.text,
                    modifier = Modifier.fillMaxWidth().clickable { expanded = !expanded }.padding(vertical = 4.dp))
                if (src.parts[part].length > 120) TextButton(onClick = { expanded = !expanded }) {
                    Text(tr(if (expanded) R.string.show_less else R.string.show_more), style = AuType.meta)
                }
            }
            if (src.parts.size > 1) Row(Modifier.fillMaxWidth().heightIn(min = 48.dp)
                .toggleable(vm.questionConfirmed, role = Role.Checkbox) { vm.questionConfirmed = it },
                verticalAlignment = Alignment.CenterVertically) {
                Checkbox(vm.questionConfirmed, null)
                Text(tr(R.string.confirm_part), style = AuType.meta, color = au.text, modifier = Modifier.padding(start = 8.dp))
            }
            VoiceInput(mic) { inputLang = it }
            OutlinedTextField(vm.questionDraft, { vm.questionDraft = it }, Modifier.fillMaxWidth(), readOnly = mic.active,
                placeholder = { Text(tr(R.string.answer_hint), style = AuType.search) },
                textStyle = AuType.search.copy(fontFamily = AuType.body(inputLang, false).fontFamily),
                minLines = 2, maxLines = 4, isError = vm.questionDraft.length > 300)
            if (vm.questionDraft.length > 300) Text(tr(R.string.ask_long), style = AuType.footer, color = au.error)
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Row(Modifier.weight(1f).heightIn(min = 48.dp).toggleable(readAloud, role = Role.Checkbox) {
                    readPreferenceSet = true
                    readAloud = it
                }, verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(readAloud, null)
                    Text(tr(R.string.speak_reply), style = AuType.meta, color = au.text,
                        modifier = Modifier.padding(horizontal = 8.dp))
                }
                Button(onClick = { if (busy && inputLang != lang) confirmSwitch = true else submit() },
                    enabled = !mic.active && vm.questionDraft.isNotBlank() && vm.questionDraft.length <= 300 && passageConfirmed(src.parts.size, part, vm.questionConfirmed)) {
                    Text(tr(R.string.ask_short), style = AuType.action)
                }
            }
        }
    }
    if (picker) PartSheet(src, part, { picker = false }) { select(it); picker = false }
}
