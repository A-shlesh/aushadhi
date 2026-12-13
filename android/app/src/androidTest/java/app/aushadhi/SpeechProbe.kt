package app.aushadhi

import android.app.Instrumentation
import android.content.Intent
import android.os.Bundle
import android.speech.tts.UtteranceProgressListener
import java.io.File
import android.speech.RecognitionSupport
import android.speech.RecognitionSupportCallback
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/** Device diagnostics for the test APK only. No microphone, audio playback or user text. */
class SpeechProbe : Instrumentation() {
    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        start()
    }

    override fun onStart() {
        val out = Bundle()
        val init = CountDownLatch(1)
        val ctx = targetContext
        val tts = TextToSpeech(ctx) { init.countDown() }
        try {
            if (init.await(10, TimeUnit.SECONDS)) {
                out.putString("engine", tts.defaultEngine)
                for (language in listOf("kn","hi","en")) {
                    val voices = tts.voices.orEmpty().filter { it.locale.language == language && !it.isNetworkConnectionRequired }
                    out.putString("tts_$language", voices.sortedByDescending { it.locale.country == "IN" }.take(8).joinToString {
                        it.name + if (TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED in it.features.orEmpty()) "(missing)" else "(installed)"
                    }.ifEmpty { "none" })
                }
            }
            for ((lang, phrase) in mapOf("hi" to "इस लेबल पर क्या लिखा है?", "en" to "What does this label say?")) {
                val file = File.createTempFile("speech-probe", ".wav", ctx.cacheDir)
                try {
                    val voice = tts.voices.orEmpty().filter {
                        it.locale.language == lang && !it.isNetworkConnectionRequired &&
                            TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED !in it.features.orEmpty()
                    }.maxWithOrNull(compareBy({ it.locale.country == "IN" }, { it.quality })) ?: continue
                    val done = CountDownLatch(1)
                    tts.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                        override fun onStart(id: String?) {}
                        override fun onDone(id: String?) { done.countDown() }
                        @Deprecated("Required by Android")
                        override fun onError(id: String?) { done.countDown() }
                    })
                    tts.setVoice(voice)
                    tts.synthesizeToFile(phrase, Bundle(), file, lang)
                    done.await(8, TimeUnit.SECONDS)
                    out.putLong("synth_bytes_$lang", file.length())
                } finally { file.delete() }
            }
            try {
                val start = System.nanoTime()
                KannadaSpeech.synthesize(ctx, "ಜ್ವರದ ಬಗ್ಗೆ ಈ ಲೇಬಲ್ ಏನು ಹೇಳುತ್ತದೆ?") { pcm ->
                    out.putInt("synth_samples_kn", pcm.size)
                    out.putLong("tts_ms", (System.nanoTime() - start) / 1_000_000)
                    val sample = FloatArray(8000 + pcm.size * 2 / 3)
                    for (i in 0 until sample.size - 8000) sample[4000+i] = pcm[i * 3 / 2]
                    val words = KannadaSpeech.recognize(ctx, sample)
                    out.putString("kn_round_trip", words)
                    out.putLong("total_ms", (System.nanoTime() - start) / 1_000_000)
                    false
                }
            } catch (e: Throwable) {
                out.putString("kn_error", e.stackTraceToString().take(900))
            }
            for (lang in listOf("kn","hi","en")) {
                val ready = CountDownLatch(1)
                var service: SpeechRecognizer? = null
                runOnMainSync {
                    if (SpeechRecognizer.isOnDeviceRecognitionAvailable(ctx)) {
                        service = SpeechRecognizer.createOnDeviceSpeechRecognizer(ctx)
                        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                            .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                            .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "$lang-IN")
                            .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
                        service?.checkRecognitionSupport(intent, ctx.mainExecutor, object : RecognitionSupportCallback {
                            override fun onSupportResult(s: RecognitionSupport) {
                                fun match(tags: List<String>) = tags.filter { it.startsWith(lang, true) }
                                out.putString("dictation_$lang", "installed=${match(s.installedOnDeviceLanguages)} pending=${match(s.pendingOnDeviceLanguages)} available=${match(s.supportedOnDeviceLanguages)}")
                                ready.countDown()
                            }
                            override fun onError(error: Int) {
                                out.putInt("error_$lang", error)
                                ready.countDown()
                            }
                        })
                    } else ready.countDown()
                }
                ready.await(6, TimeUnit.SECONDS)
                runOnMainSync { service?.destroy() }
            }
        } finally {
            tts.shutdown()
        }
        finish(0, out)
    }
}
