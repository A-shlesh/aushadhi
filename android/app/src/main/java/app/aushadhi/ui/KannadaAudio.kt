package app.aushadhi.ui

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.os.SystemClock
import app.aushadhi.KannadaSpeech
import kotlin.math.sqrt

/** Short, bounded recordings. Only Dictation.start() creates one after a tap. */
internal class KannadaRecorder {
    @Volatile var finished = false
    @Volatile var cancelled = false

    fun listen(ctx: Context, ready: () -> Unit, decoding: () -> Unit): String {
        if (ctx.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
            throw SecurityException()
        val recorder = AudioRecord.Builder()
            .setAudioSource(MediaRecorder.AudioSource.VOICE_RECOGNITION)
            .setAudioFormat(AudioFormat.Builder().setSampleRate(16000)
                .setChannelMask(AudioFormat.CHANNEL_IN_MONO).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build())
            .setBufferSizeInBytes(16000).build()
        val frame = ShortArray(640) // 40 ms
        val pcm = FloatArray(16000 * 19)
        var count = 0
        var onset = -1
        var last = 0
        var voiced = 0
        var floor = 80.0
        try {
            if (cancelled || finished) return ""
            recorder.startRecording()
            check(recorder.recordingState == AudioRecord.RECORDSTATE_RECORDING)
            ready()
            while (!cancelled && !finished && count < 16000 * 18) {
                val n = recorder.read(frame, 0, frame.size, AudioRecord.READ_BLOCKING)
                check(n > 0)
                var power = 0.0
                for (i in 0 until n) {
                    power += frame[i].toDouble() * frame[i]
                    pcm[count + i] = frame[i] / 32768f
                }
                val rms = sqrt(power / n)
                if (rms > maxOf(110.0, floor * 2.6)) {
                    if (onset < 0) onset = count
                    last = count + n
                    voiced += n
                } else {
                    floor = (floor * .93 + rms * .07).coerceIn(30.0, 400.0)
                }
                count += n
                if (voiced >= 2400 && count - last >= 20800) break
                if (voiced < 2400 && count >= 112000) break
            }
        } finally {
            try { if (recorder.recordingState == AudioRecord.RECORDSTATE_RECORDING) recorder.stop() }
            finally { recorder.release() }
        }
        if (cancelled || voiced < 2400) return ""
        decoding()
        val start = (onset - 6400).coerceAtLeast(0)
        val end = minOf(count, last + 6400)
        val input = FloatArray(end - start + 6400)
        pcm.copyInto(input, 3200, start, end)
        return if (cancelled) "" else KannadaSpeech.recognize(ctx, input)
    }
}

/** The worker owns the track. Nonblocking writes keep Stop responsive even on route changes. */
internal class KannadaOutput {
    @Volatile var cancelled = false
    fun play(ctx: Context, attributes: AudioAttributes, text: String) {
        val track = AudioTrack.Builder().setAudioAttributes(attributes)
            .setAudioFormat(AudioFormat.Builder().setSampleRate(24000)
                .setChannelMask(AudioFormat.CHANNEL_OUT_MONO).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build())
            .setBufferSizeInBytes(maxOf(24000, AudioTrack.getMinBufferSize(24000,
                AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)))
            .setTransferMode(AudioTrack.MODE_STREAM).build()
        try {
            var frames = 0
            KannadaSpeech.synthesize(ctx, text) { pcm ->
                if (cancelled) return@synthesize false
                val data = ShortArray(pcm.size + 4320)
                for (i in pcm.indices) data[i] = (pcm[i].coerceIn(-1f, 1f) * 32767).toInt().toShort()
                if (frames == 0) track.play()
                var offset = 0
                while (offset < data.size && !cancelled) {
                    val n = track.write(data, offset, data.size - offset, AudioTrack.WRITE_NON_BLOCKING)
                    check(n >= 0)
                    if (n == 0) Thread.sleep(12)
                    frames += n
                    offset += n
                }
                !cancelled
            }
            val deadline = SystemClock.elapsedRealtime() + 3000
            while (!cancelled && track.playbackHeadPosition < frames && SystemClock.elapsedRealtime() < deadline)
                Thread.sleep(15)
        } finally {
            track.release()
        }
    }
}
