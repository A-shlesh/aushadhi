package app.aushadhi

import java.util.Locale

internal fun speechTag(language: String): String = when (language) {
    "kn" -> "kn-IN"
    "hi" -> "hi-IN"
    "en" -> "en-IN"
    else -> throw IllegalArgumentException("Unsupported speech language")
}

// Accept other installed regions for the same language, never a different language.
internal fun speechLocale(language: String, installed: List<String>): String? {
    val candidates = installed.map { it.replace('_', '-') }
        .filter { Locale.forLanguageTag(it).language == language }
    return candidates.firstOrNull { it.equals(speechTag(language), ignoreCase = true) }
        ?: candidates.firstOrNull()
}

internal fun appendDictation(draft: String, result: String): String {
    val words = result.trim().replace(Regex("\\s+"), " ")
    if (words.isEmpty()) return draft
    return if (draft.isBlank()) words else draft.trimEnd() + " " + words
}

internal fun spokenAnswer(answer: Answer?, requested: ReqKey, warning: String): Narration? {
    if (requested.question.isNullOrBlank() || answer?.key != requested || answer.status != Status.Done ||
        answer.text.isBlank() || requested.lang !in setOf("en", "kn", "hi")) return null
    return Narration(requested.lang, warning + "\n" + answer.text, bundled = false)
}

/** Only a fixed localized notice can be spoken when the answer is withheld. */
internal fun failureSpeech(answer: Answer?, requested: ReqKey, notice: String): Narration? {
    if (requested.question.isNullOrBlank() || answer?.key != requested || answer.status !is Status.Failed) return null
    return Narration(requested.lang, notice, bundled = false)
}
