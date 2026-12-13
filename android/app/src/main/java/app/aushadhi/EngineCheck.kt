package app.aushadhi

import android.content.Context
import android.util.Log
import app.aushadhi.core.Prompt
import app.aushadhi.data.Medicines
import app.aushadhi.engine.GenEvent
import app.aushadhi.engine.LlamaEngine
import java.io.File

/**
 * Prefix-state cache check: runs 3 real rows with the cache off and on, compares the outputs and the time to
 * the first word. Results go to the app's files folder (engine_check.txt, readable with adb) and the log.
 */
object EngineCheck {
    private val ROWS = listOf(
        Triple("paracetamol", "directions", "en"),
        Triple("metformin", "contraindications", "kn"),
        Triple("amlodipine", "dosage", "hi"),
    )

    suspend fun run(context: Context, engine: LlamaEngine, log: (String) -> Unit) {
        val meds = Medicines.load(context)
        val system = Medicines.systemPrompt(context)
        val out = File(context.getExternalFilesDir(null), "engine_check.txt")
        out.writeText("")
        fun say(s: String) { Log.i("EngineCheck", s); out.appendText(s + "\n"); log(s) }
        for ((id, sec, lang) in ROWS) {
            val m = meds.firstOrNull { it.id == id } ?: meds.first()
            val s = m.sections.firstOrNull { it.key == sec } ?: m.sections.first()
            val prompt = Prompt.chat(system, Prompt.userMessage(m.nameIn, m.nameUs, s.title, s.chunks[0], lang))
            val results = mutableListOf<Pair<String, String>>()
            for (cache in listOf(false, true)) {
                val text = StringBuilder()
                var info = ""
                engine.generate(prompt, useCache = cache).collect { e ->
                    when (e) {
                        is GenEvent.PromptRead -> info = "prompt ${e.promptTokens} tok (reused ${e.reusedTokens}) read in ${e.millis} ms"
                        is GenEvent.Text -> text.append(e.text)
                        is GenEvent.Done -> info += "; first word ${e.firstTokenMillis} ms; ${e.generatedTokens} tok in ${e.genMillis} ms = ${"%.2f".format(e.tokensPerSecond)} tok/s"
                    }
                }
                say("${m.id}.${s.key}.$lang cache=${if (cache) "on " else "off"}: $info")
                results += (if (cache) "on" else "off") to text.toString()
            }
            val same = results[0].second == results[1].second
            say("${m.id}.${s.key}.$lang outputs identical: $same")
            if (!same) say("--- off ---\n${results[0].second}\n--- on ---\n${results[1].second}")
            else say("--- output ---\n${results[0].second}")
        }
        say("done")
    }
}
