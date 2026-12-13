package app.aushadhi

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.FileInputStream
import java.nio.channels.FileChannel
import java.text.Normalizer

/** One session per utterance. Neither PCM nor transcripts are written to storage. */
internal object KannadaSpeech {
    private val env by lazy { OrtEnvironment.getEnvironment() }

    private fun session(ctx: Context, model: String): OrtSession {
        // Map only this uncompressed APK entry. The Studio model is too large for a Java byte array.
        val bytes = ctx.assets.openFd("speech/$model.onnx").use { fd ->
            FileInputStream(fd.fileDescriptor).channel.use {
                it.map(FileChannel.MapMode.READ_ONLY, fd.startOffset, fd.length)
            }
        }
        return OrtSession.SessionOptions().use {
            it.setIntraOpNumThreads(3)
            it.setInterOpNumThreads(1)
            it.setCPUArenaAllocator(false)
            it.setMemoryPatternOptimization(false)
            env.createSession(bytes, it)
        }
    }

    private fun json(ctx: Context, name: String) =
        ctx.assets.open("speech/$name.json").bufferedReader().use { it.readText() }

    @Synchronized
    fun recognize(ctx: Context, pcm: FloatArray): String {
        require(pcm.size in 3200..320000)
        val tokens = JSONArray(json(ctx, "swanada-kn_vocab"))
        session(ctx, "swanada-preprocessor").use { frontend ->
            OnnxTensor.createTensor(env, arrayOf(pcm)).use { signal ->
                OnnxTensor.createTensor(env, longArrayOf(pcm.size.toLong())).use { size ->
                    frontend.run(mapOf("audio_signal" to signal, "length" to size)).use { features ->
                        session(ctx, "swanada-swanada_kn_ctc_int8").use { model ->
                            model.run(mapOf("audio_signal" to features[0] as OnnxTensor,
                                "length" to features[1] as OnnxTensor)).use { output ->
                                @Suppress("UNCHECKED_CAST")
                                val logits = (output[0].value as Array<Array<FloatArray>>).single()
                                return decodeKannada(logits, tokens)
                            }
                        }
                    }
                }
            }
        }
    }

    @Synchronized
    fun synthesize(ctx: Context, text: String, consume: (FloatArray) -> Boolean) {
        val vocab = JSONObject(json(ctx, "ninada-vocabs")).getJSONObject("languages").getJSONObject("kn")
        val ids = vocab.getJSONObject("char_to_id")
        val blank = vocab.getLong("blank_id")
        val chunks = kannadaChunks(text)
        // Validate the entire reply before reading any of it. Never omit unknown symbols.
        val inputs = chunks.map { chunk ->
            LongArray(chunk.length * 2 + 1) { i ->
                if (i % 2 == 0) blank else ids.getLong(chunk[i / 2].toString())
            }
        }
        session(ctx, "ninada-kn").use { tts ->
            OnnxTensor.createTensor(env, floatArrayOf(1.05f, .3f, 0f)).use { scales ->
                for (input in inputs) {
                    OnnxTensor.createTensor(env, arrayOf(input)).use { chars ->
                        tts.run(mapOf("input_ids" to chars, "scales" to scales)).use { output ->
                            @Suppress("UNCHECKED_CAST")
                            val pcm = (output[0].value as Array<FloatArray>).single()
                            check(pcm.isNotEmpty() && pcm.all { it.isFinite() })
                            if (!consume(pcm)) return
                        }
                    }
                }
            }
        }
    }
}

internal fun decodeKannada(logits: Array<FloatArray>, tokens: JSONArray) = buildString {
    var last = -1
    for (row in logits) {
        val id = row.indices.maxBy { row[it] }
        if (id != last && id > 1) append(tokens.getString(id))
        last = id
    }
}.replace('▁', ' ').trim()

private val digitsKn = "ಸೊನ್ನೆ ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು ಏಳು ಎಂಟು ಒಂಬತ್ತು".split(' ')
private val lettersKn = "ಎ ಬಿ ಸಿ ಡಿ ಇ ಎಫ್ ಜಿ ಎಚ್ ಐ ಜೆ ಕೆ ಎಲ್ ಎಂ ಎನ್ ಓ ಪಿ ಕ್ಯೂ ಆರ್ ಎಸ್ ಟಿ ಯು ವಿ ಡಬ್ಲ್ಯೂ ಎಕ್ಸ್ ವೈ ಜೆಡ್".split(' ')

internal fun kannadaChunks(raw: String): List<String> {
    val clean = Normalizer.normalize(raw, Normalizer.Form.NFC)
        .replace(Regex("[\u200c\u200d]"), "")
        .replace(Regex("""(?<=\p{Nd})\.(?=\p{Nd})"""), " ದಶಮಾಂಶ ")
        .replace(Regex("""(?<=\p{Nd})[-–](?=\p{Nd})"""), " ರಿಂದ ")
        .replace(Regex("""[a-zA-Z]+""")) { match ->
            when (val word = match.value.lowercase()) {
                "mg" -> " ಮಿಲಿಗ್ರಾಂ "
                "ml" -> " ಮಿಲಿಲೀಟರ್ "
                "mcg" -> " ಮೈಕ್ರೋಗ್ರಾಂ "
                "kg" -> " ಕಿಲೋಗ್ರಾಂ "
                else -> word.map { lettersKn[it - 'a'] }.joinToString(" ", " ", " ")
            }
        }
    val normalized = buildString {
        for (c in clean) append(when {
            c.isDigit() -> " " + digitsKn[c.digitToInt()] + " "
            c == 'ಃ' -> "ಹ"
            c == 'ಙ' -> "ಂ"
            c == '%' -> " ಪ್ರತಿಶತ "
            c == '/' -> " ಸ್ಲ್ಯಾಶ್ "
            c == '+' -> " ಪ್ಲಸ್ "
            c == '×' -> " ಗುಣಿಸು "
            c == '।' || c == '…' -> "."
            c in "–—·•" -> ","
            c in "‘’“”" -> "'"
            c == '\n' -> "\n"
            c.isWhitespace() -> " "
            else -> c.toString()
        })
    }
    val chunks = mutableListOf<String>()
    for (sentence in normalized.split(Regex("""(?<=[.!?])\s+|\n+"""))) {
        var line = ""
        for (word in sentence.split(Regex("""\s+""")).filter(String::isNotEmpty)) {
            require(word.length <= 140)
            if (line.isNotEmpty() && line.length + 1 + word.length > 140) {
                chunks.add(line)
                line = ""
            }
            line = if (line.isEmpty()) word else "$line $word"
        }
        if (line.isNotEmpty()) chunks.add(line)
    }
    require(chunks.isNotEmpty())
    return chunks
}
