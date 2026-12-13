package app.aushadhi.core

/**
 * Kotlin port of scripts/user_message.py (frozen, data/FORMAT.md) plus the chat format used in training
 * and eval (docs/MERGE_GGUF.md): no system role; one user turn = prompts/system.txt (stripped) + blank line
 * + the user message; thinking off. Unit tests check byte-identical output against the Python.
 */
object Prompt {
    val LANG_NAMES = mapOf("en" to "English", "kn" to "Kannada", "hi" to "Hindi")

    // explicit Unicode whitespace (Python \s); Android's ICU regex has no (?U) flag
    private val spaces = Regex("[\\s\\x1c-\\x1f\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]+")

    private fun norm(s: String): String =
        s.lowercase().replace("+", " and ").replace("-", " ").replace(spaces, " ").trim()

    /** 'Paracetamol (US name: acetaminophen)'; the US part only when it is not already in the Indian name. */
    fun nameLine(nameIn: String, nameUs: String): String =
        if (norm(nameIn).contains(norm(nameUs))) nameIn else "$nameIn (US name: $nameUs)"

    /** Same text as user_message.user_message(row, lang, question). */
    fun userMessage(nameIn: String, nameUs: String, sectionTitle: String, text: String, lang: String, question: String? = null): String {
        val q = if (!question.isNullOrEmpty()) "Question: $question\n" else ""
        return "Language: ${LANG_NAMES.getValue(lang)}\nMedicine: ${nameLine(nameIn, nameUs)}\nSection: $sectionTitle\n$q" +
            "Label text:\n$text"
    }

    /** The fixed start of every request: cached once after loading (prefix-state cache). */
    fun prefix(systemPrompt: String): String = "<|im_start|>user\n${pyStrip(systemPrompt)}\n\n"

    /** The full request text as the Qwen3.5 template renders it with enable_thinking = false. */
    fun chat(systemPrompt: String, userMessage: String): String =
        prefix(systemPrompt) + userMessage + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"

    /** Python str.strip(): strips Unicode whitespace (Char.isWhitespace matches it, incl. \u001c-\u001f). */
    fun pyStrip(s: String): String = s.trim { it.isWhitespace() || it in '\u001c'..'\u001f' || it == '\u0085' }
}
