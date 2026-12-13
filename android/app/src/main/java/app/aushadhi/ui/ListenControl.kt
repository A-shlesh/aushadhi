package app.aushadhi.ui

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaPlayer
import android.os.Handler
import android.os.Looper
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import app.aushadhi.Narration
import app.aushadhi.R
import app.aushadhi.ReqKey
import android.content.Intent
import android.provider.Settings

internal class ReaderPlayback {
    var pending by mutableStateOf<ReqKey?>(null)
    private var stopCurrent: (() -> Unit)? = null

    fun stop() {
        pending = null
        stopCurrent?.invoke()
        stopCurrent = null
    }

    fun play(stop: () -> Unit, start: () -> Unit) {
        this.stop()
        stopCurrent = stop
        start()
    }
}

@Composable
internal fun rememberReaderPlayback(sourceId: String): ReaderPlayback {
    val owner = LocalLifecycleOwner.current
    val playback = remember(sourceId) { ReaderPlayback() }
    DisposableEffect(playback, owner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_PAUSE) playback.stop()
        }
        owner.lifecycle.addObserver(observer)
        onDispose {
            owner.lifecycle.removeObserver(observer)
            playback.stop()
        }
    }
    return playback
}

@Composable
internal fun ListenControl(clip: Narration, playback: ReaderPlayback, reply: ReqKey? = null) {
    val context = LocalContext.current.applicationContext
    val owner = LocalLifecycleOwner.current
    val player = remember(clip, context) { ReaderPlayer(context, clip) }
    DisposableEffect(player) { onDispose { player.stop() } }
    if (reply != null && playback.pending == reply) {
        LaunchedEffect(player, reply) {
            if (playback.pending == reply && owner.lifecycle.currentState.isAtLeast(Lifecycle.State.RESUMED))
                playback.play(player::stop, player::play)
            else playback.pending = null
        }
    }
    val au = LocalAu.current
    Row(verticalAlignment = Alignment.CenterVertically) {
        TextButton(onClick = { if (player.active) playback.stop() else playback.play(player::stop, player::play) }) {
            Icon(if (player.active) Icons.Default.Stop else Icons.AutoMirrored.Filled.VolumeUp, null, tint = au.action)
            Spacer(Modifier.width(6.dp))
            Text(tr(if (player.active) R.string.stop_audio else R.string.listen), style = AuType.action, color = au.action)
        }
        if (!player.failed && player.recorded) Text(tr(R.string.voice_pack),
            style = AuType.footer, color = au.secondary)
    }
    if (player.failed) {
        Text(tr(R.string.voice_missing), style = AuType.footer, color = au.caution,
            modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        TextButton(onClick = {
            val setup = Intent(TextToSpeech.Engine.ACTION_INSTALL_TTS_DATA).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            runCatching { context.startActivity(setup) }.onFailure {
                runCatching { context.startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
            }
        }) { Text(tr(R.string.voice_setup)) }
    }
}

private class ReaderPlayer(private val context: Context, private val clip: Narration) {
    var active by mutableStateOf(false); private set
    var failed by mutableStateOf(false); private set
    var recorded by mutableStateOf(clip.bundled && runCatching { context.assets.openFd(clip.path).use { true } }.getOrDefault(false))
        private set
    private val handler = Handler(Looper.getMainLooper())
    private val audio = context.getSystemService(AudioManager::class.java)
    private val attributes = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()
    private var focus: AudioFocusRequest? = null
    private var media: MediaPlayer? = null
    private var speech: TextToSpeech? = null
    private var local: KannadaOutput? = null
    private var session = 0

    fun stop() {
        session++
        local?.cancelled = true
        local = null
        active = false
        handler.removeCallbacksAndMessages(null)
        media?.release()
        media = null
        speech?.stop()
        speech?.shutdown()
        speech = null
        focus?.let { audio.abandonAudioFocusRequest(it) }
        focus = null
    }

    private fun finish(id: Int, error: Boolean = false) {
        if (id != session) return
        failed = error
        stop()
    }

    fun play() {
        val id = ++session
        active = true
        failed = false
        val request = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT)
            .setAudioAttributes(attributes).setOnAudioFocusChangeListener({ change ->
                if (change < 0) finish(id)
            }, handler).build()
        focus = request
        if (audio.requestAudioFocus(request) != AudioManager.AUDIOFOCUS_REQUEST_GRANTED) {
            finish(id, true)
            return
        }
        handler.postDelayed({ finish(id, true) }, 300_000)
        if (!recorded) return speak(id)
        try {
            val mp = MediaPlayer()
            media = mp
            mp.setAudioAttributes(attributes)
            context.assets.openFd(clip.path).use { mp.setDataSource(it) }
            mp.setOnCompletionListener { finish(id) }
            mp.setOnErrorListener { _, _, _ -> speak(id); true }
            mp.setOnPreparedListener { if (session == id && media === it) it.start() }
            mp.prepareAsync()
        } catch (_: Exception) {
            speak(id)
        }
    }

    private fun speak(id: Int) {
        if (id != session || speech != null || local != null) return
        media?.release()
        media = null
        recorded = false
        if (clip.lang == "kn") {
            val output = KannadaOutput()
            local = output
            Thread({
                val result = runCatching { output.play(context, attributes, clip.text) }
                handler.post { if (id == session && local === output) {
                    local = null
                    if (result.isSuccess) finish(id) else systemSpeech(id)
                } }
            }, "KannadaPlayback").start()
            return
        }
        systemSpeech(id)
    }

    private fun systemSpeech(id: Int) {
        try {
            speech = TextToSpeech(context) { status ->
                handler.post {
                    if (session != id) return@post
                    val tts = speech
                    if (tts == null || status != TextToSpeech.SUCCESS || !runCatching { startSpeech(id, tts) }.getOrDefault(false))
                        finish(id, true)
                }
            }
        } catch (_: Exception) {
            finish(id, true)
        }
    }

    private fun startSpeech(id: Int, tts: TextToSpeech): Boolean {
        if (clip.text.length > TextToSpeech.getMaxSpeechInputLength()) return false
        val voice = tts.voices.orEmpty().filter {
            it.locale.language == clip.lang && !it.isNetworkConnectionRequired &&
                TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED !in it.features.orEmpty()
        }.maxWithOrNull(compareBy({ it.locale.country == "IN" }, { it.quality })) ?: return false
        if (tts.setVoice(voice) != TextToSpeech.SUCCESS || tts.voice?.name != voice.name) return false
        tts.setAudioAttributes(attributes)
        tts.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(utteranceId: String?) {}
            override fun onDone(utteranceId: String?) { handler.post { finish(id) } }
            @Deprecated("Required by Android")
            override fun onError(utteranceId: String?) { handler.post { finish(id, true) } }
        })
        return tts.speak(clip.text, TextToSpeech.QUEUE_FLUSH, null, "example-$id") == TextToSpeech.SUCCESS
    }
}
