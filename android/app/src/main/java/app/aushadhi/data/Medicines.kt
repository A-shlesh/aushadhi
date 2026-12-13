package app.aushadhi.data

import android.content.Context
import org.json.JSONArray

data class Section(val key: String, val title: String, val chunks: List<String>, val flags: List<List<String>>)
data class Medicine(val id: String, val nameIn: String, val nameUs: String, val rxOtc: String, val route: String, val sections: List<Section>, val labelDate: String? = null)

/** The 205 medicines and their cleaned label chunks (assets/medicines.json, built by scripts/make_app_data.py). */
object Medicines {
    @Volatile private var cache: List<Medicine>? = null

    fun load(context: Context): List<Medicine> = cache ?: synchronized(this) {
        cache ?: parse(context.assets.open("medicines.json").bufferedReader(Charsets.UTF_8).readText()).also { cache = it }
    }

    fun systemPrompt(context: Context): String =
        context.assets.open("system.txt").bufferedReader(Charsets.UTF_8).readText()

    internal fun parse(json: String): List<Medicine> {
        val arr = JSONArray(json)
        return (0 until arr.length()).map { i ->
            val m = arr.getJSONObject(i)
            val secs = m.getJSONArray("sections")
            Medicine(
                m.getString("id"), m.getString("name_in"), m.getString("name_us"), m.getString("rx_otc"), m.getString("route"),
                (0 until secs.length()).map { j ->
                    val s = secs.getJSONObject(j)
                    val ch = s.getJSONArray("chunks")
                    val fl = s.getJSONArray("flags")
                    Section(s.getString("section"), s.getString("title"),
                        (0 until ch.length()).map { ch.getString(it) },
                        (0 until fl.length()).map { k -> fl.getJSONArray(k).let { a -> (0 until a.length()).map { a.getString(it) } } })
                }, m.optString("label_date").takeIf { it.isNotEmpty() })
        }
    }
}
