package app.aushadhi

import org.json.JSONObject
import java.security.MessageDigest

/** Only a fixed, public passage can supply narration. Live replies use a separate on-device speech path. */
internal class PreparedExamples(json: String) {
    private val examples = JSONObject(json)

    fun find(source: Source, key: ReqKey): Narration? {
        if (source.origin != Origin.US_LABEL || source.id != key.sourceId || key.question != null ||
            source.parts.size != 1 || key.part != 0 || key.lang !in setOf("en", "kn", "hi")) return null
        val entry = examples.optJSONObject("${source.id}.0") ?: return null
        val passage = source.parts.single()
        if (entry.optString("source") != passage) return null
        val text = entry.optString(key.lang)
        if (!passesBasicChecks(passage, key.lang, text)) return null
        return Narration(key.lang, text)
    }

    /**
     * A narrow extractive path for public Uses summaries. Match the entire question so
     * personal, multi-part or dosage questions cannot get a canned treatment response.
     * Question language can differ from the requested answer language in history.
     */
    fun answer(source: Source, key: ReqKey): Answer? {
        val question = key.question?.lowercase()?.trim()?.trimEnd('?', '.', '।', '？')
            ?.replace(Regex("""\s+"""), " ")?.trim() ?: return null
        val fever = feverQuestions.any { it.matches(question) }
        if (!fever && useQuestions.none { it.matches(question) }) return null
        if (source.sectionTitle.lowercase() != "uses" && !source.id.endsWith(".uses")) return null
        val prepared = find(source, key.copy(question = null)) ?: return null
        val text = if (fever) {
            val first = prepared.text.takeWhile { it !in ".।\n" }
            val keyword = when (key.lang) { "hi" -> "बुखार"; "kn" -> "ಜ್ವರ"; else -> "fever" }
            if (keyword !in first || "fever" !in source.parts.single().lowercase()) return null
            prepared.text.take(first.length + 1) + "\n" + prepared.text.substringAfterLast('\n')
        } else prepared.text
        if (!passesBasicChecks(source.parts.single(), key.lang, text, question = true)) return null
        return Answer(key, Status.Done, text, fromSummary = true)
    }
}

private val feverQuestions = listOf(
    Regex("what does (this|the) label say about fever"),
    Regex("does (it|this|this medicine) (help with|reduce|lower) fever"),
    Regex("(ಈ )?ಲೇಬಲ್(ನಲ್ಲಿ)? ಜ್ವರದ ಬಗ್ಗೆ ಏನು (ಹೇಳುತ್ತದೆ|ಹೇಳಿದೆ|ಬರೆದಿದೆ)"),
    Regex("ಜ್ವರದ ಬಗ್ಗೆ (ಈ )?ಲೇಬಲ್(ನಲ್ಲಿ)? ಏನು (ಹೇಳುತ್ತದೆ|ಹೇಳಿದೆ|ಬರೆದಿದೆ)"),
    Regex("ಇದು ಜ್ವರವನ್ನು (ಇಳಿಸುತ್ತದೆಯೇ|ಕಡಿಮೆ ಮಾಡುತ್ತದೆಯೇ)"),
    Regex("(इस )?लेबल (पर |में )?बुखार के बारे में क्या (लिखा है|बताया गया है|कहा गया है|कहता है)"),
    Regex("बुखार के बारे में (इस |यह |ये )?लेबल (पर |में )?क्या (लिखा है|बताया गया है|कहा गया है|कहता है)"),
    Regex("क्या (यह|ये) (दवा )?बुखार कम करत[ाी] है")
)

private val useQuestions = listOf(
    Regex("what is (this|it|this medicine|this medication|this drug) (used )?for"),
    Regex("what are the uses of this medicine"),
    Regex("ಈ (ಔಷಧಿ|ಔಷಧ|ಮದ್ದು) (ಯಾವುದಕ್ಕೆ|ಏತಕ್ಕೆ|ಯಾವ ಕೆಲಸಕ್ಕೆ)( ಬಳಸುತ್ತಾರೆ| ಉಪಯೋಗಿಸುತ್ತಾರೆ| ಬಳಸಲಾಗುತ್ತದೆ)?"),
    Regex("ಈ (ಔಷಧಿಯನ್ನು|ಔಷಧವನ್ನ|ಔಷಧವನ್ನು|ಮದ್ದನ್ನು) (ಯಾವುದಕ್ಕೆ|ಏತಕ್ಕೆ|ಯಾಕೆ) (ಬಳಸುತ್ತಾರೆ|ಉಪಯೋಗಿಸುತ್ತಾರೆ|ಬಳಸಲಾಗುತ್ತದೆ)"),
    Regex("(यह|ये) (दवा|दवाई) (किस काम आती है|किस काम की है|किस लिए है|किसलिए है|किस लिए इस्तेमाल होती है)"),
    Regex("इस (दवा|दवाई) का (उपयोग|इस्तेमाल) किस ?लिए (होता है|किया जाता है)")
)

internal data class Narration(val lang: String, val text: String, val bundled: Boolean = true) {
    // Changing even punctuation invalidates stale audio.
    val path: String by lazy {
        val hash = MessageDigest.getInstance("SHA-256").digest(text.toByteArray())
            .joinToString("") { "%02x".format(it) }
        "narration/$lang-$hash.mp3"
    }
}

internal fun shouldAutoExplain(key: ReqKey, history: List<ReqKey>): Boolean =
    history.none { it.sourceId == key.sourceId && it.part == key.part && it.question != null }
