package app.aushadhi.engine

import android.content.Context
import android.net.Uri
import android.os.ParcelFileDescriptor
import android.os.SystemClock
import android.util.Log
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.withContext

enum class FinishReason {
    COMPLETE, LIMIT, DECODE_ERROR, STOPPED;

    companion object {
        fun fromNative(code: Int) = when (code) {
            0 -> COMPLETE
            1 -> LIMIT
            else -> DECODE_ERROR
        }
    }
}

/** One generation's events, in order: [PromptRead], then [Text] pieces, then [Done]. */
sealed class GenEvent {
    /** The prompt was read. [reusedTokens] of [promptTokens] came from the prefix-state cache. */
    data class PromptRead(val promptTokens: Int, val reusedTokens: Int, val millis: Long) : GenEvent()
    data class Text(val text: String, val tokens: Int, val millis: Long) : GenEvent()  // tokens and ms since the prompt was read
    data class Done(
        val generatedTokens: Int,
        val genMillis: Long,
        val firstTokenMillis: Long,  // request start -> first text piece
        val reason: FinishReason,
    ) : GenEvent() {
        val tokensPerSecond: Double get() = if (genMillis > 0) generatedTokens * 1000.0 / genMillis else 0.0
    }
}

sealed class EngineState {
    data object NotLoaded : EngineState()
    enum class Stage { OPENING, LOADING, PREFIX }
    data class Loading(val step: Stage) : EngineState()
    data class Ready(val loadMillis: Long, val prefixMillis: Long, val prefixTokens: Int) : EngineState()
    data object Busy : EngineState()
    data class Failed(val message: String) : EngineState()
}

/**
 * The on-device model: llama.cpp b12843 through JNI, one request at a time on one thread.
 * The model file is never copied: it is opened from the user's pick (Storage Access Framework) and
 * memory-mapped from the open file descriptor.
 */
class LlamaEngine private constructor(private val nativeLibDir: String) {

    companion object {
        private const val TAG = "LlamaEngine"
        const val N_CTX = 4096          // as in the eval; prompts are 1,100-1,350 tokens, Kannada outputs up to ~650
        const val MAX_TOKENS = 1024     // configs/aushadhi-r1-qwen2pre.json

        @Volatile private var instance: LlamaEngine? = null
        fun get(context: Context): LlamaEngine = instance ?: synchronized(this) {
            instance ?: LlamaEngine(context.applicationInfo.nativeLibraryDir).also { instance = it }
        }
    }

    @OptIn(ExperimentalCoroutinesApi::class)
    private val thread: CoroutineDispatcher = Dispatchers.IO.limitedParallelism(1)
    private var nativeReady = false
    private var pfd: ParcelFileDescriptor? = null

    private val _state = MutableStateFlow<EngineState>(EngineState.NotLoaded)
    val state: StateFlow<EngineState> = _state.asStateFlow()

    private val stopVersion = java.util.concurrent.atomic.AtomicLong()

    /** Load the GGUF the user picked, then read [prefix] once and keep its state. */
    suspend fun load(context: Context, uri: Uri, prefix: String, threads: Int) = withContext(thread) {
        if (_state.value is EngineState.Busy) return@withContext
        try {
            if (!nativeReady) {
                NativeLlama.init(nativeLibDir)
                nativeReady = true
                Log.i(TAG, NativeLlama.systemInfo())
            }
            if (pfd != null) { NativeLlama.unload(); pfd?.close(); pfd = null }
            _state.value = EngineState.Loading(EngineState.Stage.OPENING)
            val fd = context.contentResolver.openFileDescriptor(uri, "r")
                ?: error("Cannot open the model file")
            pfd = fd
            _state.value = EngineState.Loading(EngineState.Stage.LOADING)
            val t0 = SystemClock.elapsedRealtime()
            val rc = NativeLlama.load(fd.fd, N_CTX, threads)
            if (rc != 0) { fd.close(); pfd = null; error("The model could not be loaded (code $rc)") }
            val loadMs = SystemClock.elapsedRealtime() - t0
            _state.value = EngineState.Loading(EngineState.Stage.PREFIX)
            val t1 = SystemClock.elapsedRealtime()
            val n = NativeLlama.cachePrefix(prefix)
            val prefixMs = SystemClock.elapsedRealtime() - t1
            if (n <= 0) Log.w(TAG, "prefix cache failed ($n); requests will read the whole prompt")
            Log.i(TAG, "load ${loadMs} ms, prefix $n tokens in ${prefixMs} ms")
            _state.value = EngineState.Ready(loadMs, prefixMs, n)
        } catch (e: Throwable) {
            Log.e(TAG, "load failed", e)
            _state.value = EngineState.Failed(e.message ?: e.toString())
        }
    }

    fun stop() { stopVersion.incrementAndGet() }

    /** Run one single-turn request. [prompt] is the full chat-formatted text (see PromptBuilder). */
    fun generate(prompt: String, useCache: Boolean = true, maxTokens: Int = MAX_TOKENS): Flow<GenEvent> =
        generateRequest(prompt, useCache, maxTokens, stopVersion.get())

    // Capture the version before dispatch so a very fast Stop survives the thread handoff.
    private fun generateRequest(prompt: String, useCache: Boolean, maxTokens: Int, version: Long): Flow<GenEvent> = flow {
        val ready = _state.value
        check(ready is EngineState.Ready) { "The model is not ready" }
        if (stopVersion.get() != version) {
            emit(GenEvent.Done(0, 0, -1, FinishReason.STOPPED))
            return@flow
        }
        _state.value = EngineState.Busy
        try {
            val t0 = SystemClock.elapsedRealtime()
            val n = NativeLlama.start(prompt, maxTokens, useCache)
            if (n < 0) error(if (n == -3) "Input too long. Shorten the label or question and try again." else "The model failed to read the text ($n)")
            val t1 = SystemClock.elapsedRealtime()
            emit(GenEvent.PromptRead(n, NativeLlama.reusedTokens(), t1 - t0))
            var first = -1L
            while (stopVersion.get() == version) {
                val piece = NativeLlama.next() ?: break
                if (piece.isNotEmpty()) {
                    if (first < 0) first = SystemClock.elapsedRealtime() - t0
                    emit(GenEvent.Text(piece, NativeLlama.generatedTokens(), SystemClock.elapsedRealtime() - t1))
                }
            }
            val t2 = SystemClock.elapsedRealtime()
            emit(GenEvent.Done(NativeLlama.generatedTokens(), t2 - t1, first,
                if (stopVersion.get() != version) FinishReason.STOPPED else FinishReason.fromNative(NativeLlama.finishReason())))
        } finally {
            _state.value = ready
        }
    }.flowOn(thread)
}
