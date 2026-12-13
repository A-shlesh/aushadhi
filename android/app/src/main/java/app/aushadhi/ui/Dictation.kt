package app.aushadhi.ui

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import androidx.core.net.toUri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.speech.RecognitionListener
import android.speech.RecognitionSupport
import android.speech.RecognitionSupportCallback
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import app.aushadhi.R
import app.aushadhi.speechLocale
import app.aushadhi.speechTag

/** One utterance at a time. Aushadhi never opens a network recognizer or stores raw audio. */
internal class Dictation(private val ctx: Context, val lang: String, private val accept: (String) -> Unit) {
    private var service: SpeechRecognizer? = null
    private var local: KannadaRecorder? = null
    private var tag = speechTag(lang)
    private val timer = Handler(Looper.getMainLooper())
    private var closed = false
    var status by mutableIntStateOf(R.string.mic_hint); private set
    var active by mutableStateOf(false); private set
    var partial by mutableStateOf(""); private set
    var offerPack by mutableStateOf(false); private set

    private fun intent() = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
        .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        .putExtra(RecognizerIntent.EXTRA_LANGUAGE, tag)
        .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
        .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
        .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)

    private fun open(): SpeechRecognizer? {
        if (closed) return null
        return runCatching {
            if (SpeechRecognizer.isOnDeviceRecognitionAvailable(ctx))
                SpeechRecognizer.createOnDeviceSpeechRecognizer(ctx) else null
        }.getOrNull()?.also { service = it }
    }

    // Capability check only. Recording always requires a separate, explicit tap.
    fun check() {
        if (lang == "kn" || closed || service != null || active) return
        val probe = open() ?: return end(R.string.mic_unavailable)
        runCatching {
            probe.checkRecognitionSupport(intent(), ctx.mainExecutor, object : RecognitionSupportCallback {
                override fun onSupportResult(support: RecognitionSupport) {
                    if (service !== probe) return
                    val local = speechLocale(lang, support.installedOnDeviceLanguages)
                    val available = speechLocale(lang, support.supportedOnDeviceLanguages)
                    val pending = speechLocale(lang, support.pendingOnDeviceLanguages)
                    tag = local ?: pending ?: available ?: speechTag(lang)
                    offerPack = local == null && pending == null && available != null
                    end(when {
                        local != null -> R.string.mic_hint
                        pending != null -> R.string.mic_loading
                        offerPack -> R.string.mic_unavailable
                        else -> R.string.mic_hint // Some engines cannot enumerate their languages.
                    })
                }
                override fun onError(error: Int) { if (service === probe) end(R.string.mic_hint) }
            })
        }.onFailure { if (service === probe) end(R.string.mic_hint) }
    }

    fun download() {
        end(R.string.mic_loading)
        val recognizer = open() ?: return end(R.string.mic_unavailable)
        runCatching { recognizer.triggerModelDownload(intent()) }
            .onSuccess { offerPack = false }
            .onFailure { end(R.string.mic_unavailable) }
    }

    fun denied() = end(R.string.mic_denied)

    fun start() {
        if (closed || active) return
        end(R.string.mic_start)
        if (lang == "kn") return startKannada()
        val mic = open() ?: return end(R.string.mic_unavailable)
        active = true
        offerPack = false
        timer.postDelayed({ if (service === mic) end(R.string.mic_retry) }, 30_000)
        try {
            mic.setRecognitionListener(object : RecognitionListener {
                override fun onReadyForSpeech(params: Bundle?) {
                    if (service === mic && status == R.string.mic_start) status = R.string.mic_ready
                }
                override fun onBeginningOfSpeech() = onReadyForSpeech(null)
                override fun onRmsChanged(rmsdB: Float) {}
                override fun onBufferReceived(buffer: ByteArray?) {}
                override fun onEvent(eventType: Int, params: Bundle?) {}
                override fun onEndOfSpeech() { if (service === mic) waiting() }
                override fun onPartialResults(partialResults: Bundle?) {
                    if (service === mic) partial = first(partialResults).orEmpty()
                }
                override fun onResults(results: Bundle?) {
                    if (service !== mic) return
                    val words = first(results) ?: return end(R.string.mic_retry)
                    end(R.string.mic_review)
                    accept(words)
                }
                override fun onError(error: Int) {
                    if (service !== mic) return
                    offerPack = error == SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE
                    end(when (error) {
                        SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS -> R.string.mic_denied
                        SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED, SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE,
                        SpeechRecognizer.ERROR_NETWORK, SpeechRecognizer.ERROR_NETWORK_TIMEOUT -> R.string.mic_unavailable
                        else -> R.string.mic_retry
                    })
                }
            })
            mic.startListening(intent())
        } catch (_: SecurityException) {
            denied()
        } catch (_: RuntimeException) {
            end(R.string.mic_unavailable)
        }
    }

    private fun startKannada() {
        val recorder = KannadaRecorder()
        local = recorder
        active = true
        timer.postDelayed({ if (local === recorder) end(R.string.mic_retry) }, 45_000)
        Thread({
            val result = runCatching {
                recorder.listen(ctx, ready = {
                    timer.post { if (local === recorder && !recorder.finished) status = R.string.mic_ready }
                }, decoding = {
                    timer.post { if (local === recorder) status = R.string.mic_wait }
                })
            }
            timer.post {
                if (local !== recorder) return@post
                val words = result.getOrNull().orEmpty()
                when {
                    result.exceptionOrNull() is SecurityException -> denied()
                    words.isBlank() -> end(R.string.mic_retry)
                    else -> { end(R.string.mic_review); accept(words) }
                }
            }
        }, "KannadaDictation").start()
    }

    private fun first(bundle: Bundle?) = bundle?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
        ?.firstOrNull { it.isNotBlank() }

    private fun waiting() {
        status = R.string.mic_wait
        timer.removeCallbacksAndMessages(null)
        timer.postDelayed({ end(R.string.mic_retry) }, 6_000)
    }

    fun finish() {
        if (!active || status == R.string.mic_wait) return
        local?.let {
            status = R.string.mic_wait
            it.finished = true
            return
        }
        waiting()
        runCatching { service?.stopListening() }.onFailure { end(R.string.mic_retry) }
    }

    fun cancel() = end(R.string.mic_hint)
    fun dispose() { closed = true; cancel() }

    private fun end(message: Int) {
        local?.cancelled = true
        local = null
        val old = service
        service = null // Ignore late callbacks, including after language changes or closing the sheet.
        timer.removeCallbacksAndMessages(null)
        if (active) runCatching { old?.cancel() }
        runCatching { old?.destroy() }
        active = false
        partial = ""
        status = message
    }
}

@Composable
internal fun rememberDictation(lang: String, accept: (String) -> Unit): Dictation {
    val context = LocalContext.current.applicationContext
    val owner = LocalLifecycleOwner.current
    val currentAccept by rememberUpdatedState(accept)
    val mic = remember(lang, context) { Dictation(context, lang) { currentAccept(it) } }
    DisposableEffect(owner, mic) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_PAUSE && mic.active) mic.cancel()
        }
        owner.lifecycle.addObserver(observer)
        mic.check()
        onDispose {
            owner.lifecycle.removeObserver(observer)
            mic.dispose()
        }
    }
    return mic
}

@Composable
internal fun VoiceInput(mic: Dictation, choose: (String) -> Unit) {
    val au = LocalAu.current
    val context = LocalContext.current
    val keyboard = LocalSoftwareKeyboardController.current
    val owner = LocalLifecycleOwner.current
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { allowed ->
        if (!allowed) mic.denied()
        else if (owner.lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) mic.start()
    }
    Column(Modifier.fillMaxWidth()) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
            TextButton(onClick = {
                keyboard?.hide()
                if (mic.active) mic.finish()
                else if (context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED)
                    mic.start()
                else permission.launch(Manifest.permission.RECORD_AUDIO)
            }, enabled = mic.status != R.string.mic_wait, modifier = Modifier.weight(1f, fill = false)) {
                Icon(if (mic.active) Icons.Default.Stop else Icons.Default.Mic, null)
                Spacer(Modifier.width(6.dp))
                Text(tr(if (mic.active) R.string.mic_finish else R.string.speak_question), style = AuType.action)
            }
            if (mic.active) TextButton(onClick = mic::cancel) { Text(tr(R.string.cancel)) }
            else LanguageControl(mic.lang, choose, label = tr(R.string.speech_language))
        }
        if (mic.status != R.string.mic_hint) Text(mic.partial.ifBlank { tr(mic.status) }, style = AuType.footer, color = if (mic.active) au.action else au.secondary,
            modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        if (mic.offerPack) TextButton(onClick = mic::download) { Text(tr(R.string.mic_download)) }
        if (mic.status == R.string.mic_denied) TextButton(onClick = {
            runCatching { context.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                ("package:" + context.packageName).toUri())) }
        }) { Text(tr(R.string.mic_settings)) }
    }
}
