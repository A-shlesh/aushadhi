package app.aushadhi.core

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.File

/**
 * The Kotlin ports must give byte-identical text to the Python (fixtures from scripts/make_app_fixtures.py):
 * 10 user messages (3 with a Question: line, checked against the frozen eval prompts) and 10 real label
 * sections split by chunk().
 */
class PortsTest {
    private val fx: JSONObject by lazy {
        val stream = javaClass.classLoader!!.getResourceAsStream("fixtures.json")
        JSONObject(stream.bufferedReader(Charsets.UTF_8).readText())
    }

    @Test
    fun userMessageMatchesPython() {
        val cases = fx.getJSONArray("user_message")
        assertEquals(10, cases.length())
        var questions = 0
        for (i in 0 until cases.length()) {
            val c = cases.getJSONObject(i)
            val r = c.getJSONObject("row")
            val q = if (c.isNull("question")) null else c.getString("question")
            if (q != null) questions++
            val got = Prompt.userMessage(r.getString("name_in"), r.getString("name_us_display"),
                r.getString("section_title"), r.getString("text"), c.getString("lang"), q)
            assertEquals("case $i", c.getString("expected"), got)
        }
        assertEquals(3, questions)
    }

    @Test
    fun chunkMatchesPython() {
        val cases = fx.getJSONArray("chunk")
        assertEquals(10, cases.length())
        for (i in 0 until cases.length()) {
            val c = cases.getJSONObject(i)
            val exp = c.getJSONArray("expected").let { a -> (0 until a.length()).map { a.getString(it) } }
            assertEquals(c.getString("id"), exp, Chunker.chunk(c.getString("text")))
        }
    }

    @Test
    fun chatFormatMatchesTraining() {
        // docs/MERGE_GGUF.md: <|im_start|>user\n{system.txt stripped}\n\n{user message}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n
        val system = File("../../prompts/system.txt").readText(Charsets.UTF_8)
        val chat = Prompt.chat(system, "Language: English")
        assertEquals("<|im_start|>user\n" + system.trim() + "\n\nLanguage: English<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n", chat)
        assert(chat.startsWith(Prompt.prefix(system)))
    }
}
