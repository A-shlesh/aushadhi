package app.aushadhi

import app.aushadhi.core.Chunker
import app.aushadhi.engine.FinishReason

/** A scanned label is a new document. Verification belongs to its exact fields. */
data class LabelDraft(
    val name: String = "",
    val section: String = AppViewModel.DEFAULT_SECTION,
    val text: String = "",
    val scanUri: String? = null,
    val checked: Boolean = false,
) {
    val occupied get() = text.isNotEmpty() || name.isNotEmpty() || scanUri != null || section != AppViewModel.DEFAULT_SECTION
    val canExplain get() = usableEnglish(text) && (scanUri == null || checked)

    fun edited(name: String = this.name, section: String = this.section, text: String = this.text) =
        copy(name = name, section = section, text = text, checked = false)

    fun source(revision: Int): Source? {
        if (!canExplain) return null
        val parts = Chunker.chunk(text.trim())
        if (parts.isEmpty()) return null
        val medicine = name.trim().ifEmpty { AppViewModel.NO_NAME }
        return Source("draft-$revision", medicine, medicine, name.trim().ifEmpty { "My label" },
            null, section, parts, Origin.YOUR_LABEL)
    }
}

internal fun finishStatus(reason: FinishReason, text: String, stopping: Boolean): Status = when {
    stopping || reason == FinishReason.STOPPED -> Status.Stopped
    reason == FinishReason.LIMIT -> Status.Failed(R.string.incomplete)
    reason != FinishReason.COMPLETE -> Status.Failed(R.string.failed)
    text.isBlank() -> Status.Failed(R.string.failed)
    else -> Status.Done
}

// Do not route a question by token overlap. The selected passage is always explicit.
internal fun passageConfirmed(count: Int, selected: Int, confirmed: Boolean): Boolean =
    selected in 0 until count && (count == 1 || confirmed)

internal fun usableEnglish(text: String): Boolean {
    val words = Regex("[a-zA-Z]{2,}").findAll(text).map { it.value.lowercase() }
        .filterNot { it in setOf("mrp", "exp", "mfg", "batch", "price", "lot", "rs", "mg", "ml") }
    return words.take(2).count() >= 2 && text.count { it in 'A'..'Z' || it in 'a'..'z' } >= 6
}

private val quantity = Regex("""(?<![0-9.])(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)\s*(?:mcg|µg|μg|mg|g|mL|ml|L|IU|units?|%)(?:/(?:kg|mL|ml|day|hr|h))?(?![A-Za-z])""")
internal fun amounts(text: String) = quantity.findAll(text.replace(Regex("""(?<=\d),(?=\d{3}\b)"""), ""))
    .map { it.value.replace(Regex("""\s+"""), "") }.toSet()

private val endings = mapOf(
    "en" to "Ask your doctor or pharmacist if you have any questions.",
    "kn" to "ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ.",
    "hi" to "कोई भी सवाल हो तो अपने डॉक्टर या फार्मासिस्ट से पूछें।",
)

/** Only canonicalize spacing before an already exact closing sentence. Never supply missing content. */
internal fun formatClosing(lang: String, text: String): String {
    val output = text.trim()
    val closing = endings[lang] ?: return output
    if (!output.endsWith(closing)) return output
    val before = output.removeSuffix(closing)
    if (before.isBlank() || !before.last().isWhitespace()) return output
    return before.trimEnd() + "\n" + closing
}

/** Conservative presentation checks only. These cannot establish semantic or clinical correctness. */
/** [asked]: the user's question; a refusal may repeat its numbers ("I cannot say if you can take 3 tablets"). */
internal fun passesBasicChecks(source: String, lang: String, output: String, question: Boolean = false, asked: String = ""): Boolean {
    val end = endings[lang] ?: return false
    if (output.trim().substringAfterLast('\n').trim() != end) return false
    val body = output.trim().removeSuffix(end).trim()
    if (body.isEmpty() || body.contains("<|") || body.contains('\uFFFD')) return false
    val native = when (lang) {
        "kn" -> body.count { it in '\u0c80'..'\u0cff' && it.isLetter() }
        "hi" -> body.count { it in '\u0900'..'\u097f' && it.isLetter() }
        else -> body.count { it in 'a'..'z' || it in 'A'..'Z' }
    }
    if (native < 3 || native * 3 < body.count(Char::isLetter)) return false
    if (body.any { it.isDigit() && it !in '0'..'9' }) return false
    if (!(amounts(source) + amounts(asked)).containsAll(amounts(body))) return false
    val numbers = Regex("""\d+(?:\.\d+)?""")
    val allowed = numbers.findAll(source + "\n" + asked).map { it.value }.toSet()
    if (numbers.findAll(body).any { it.value !in allowed }) return false
    if (!conceptsMatch(source, lang, body, question)) return false
    // Quarantine the incoherent wording actually observed in the on-device review.
    if (lang == "hi" && "मिलाकर हुज्जत" in body.replace("़", "")) return false
    return true
}

private val infectionTerms = listOf("infect", "fungal", "fungus", "bacteri", "viral", "virus", "sepsis")

/** Narrow warning signals, not a translation validator. Allow questions to address just one symptom. */
internal fun conceptsMatch(source: String, lang: String, body: String, question: Boolean = false): Boolean {
    val english = source.lowercase()
    val words = body.lowercase().replace("़", "")
    val infection = when (lang) {
        "kn" -> "ಸೋಂಕ" in words || "ಇನ್ಫೆಕ್ಷ" in words
        "hi" -> "संक्रमण" in words || "इन्फेक्शन" in words || "इंफेक्शन" in words
        else -> "infection" in words
    }
    // A plain-language explanation can say "infection" for technical terms such as fungal keratitis.
    if (infection && infectionTerms.none { it in english }) return false
    // Reject specific invented pain sites seen in answers to general pain questions.
    if ("pain" in english || "ache" in english) {
        val compact = words.replace(Regex("""\s+"""), "")
        if (listOf("ಹೊಟ್ಟೆನೋ", "पेटमेंदर्द", "पेटदर्द", "stomachache", "stomachpain").any { it in compact } &&
            listOf("stomach", "abdom", "gastric", "belly").none { it in english }) return false
        if (listOf("ಉಗುರುನೋ", "ನಖನೋ", "नाखूनमेंदर्द", "nailpain").any { it in compact } &&
            "nail" !in english) return false
    }
    if (!question && "common cold" in english && "temporarily" in english && "fever" in english) {
        return when (lang) {
            "hi" -> ("जुकाम" in words || "सर्दी" in words) && ("बुखार" in words || "ज्वर" in words)
            "kn" -> ("ನೆಗಡಿ" in words || "ಶೀತ" in words) && "ಜ್ವರ" in words
            else -> "cold" in words && "fever" in words
        }
    }
    return true
}
