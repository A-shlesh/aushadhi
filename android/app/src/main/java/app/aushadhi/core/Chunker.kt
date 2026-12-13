package app.aushadhi.core

/**
 * Kotlin port of scripts/label_text.py units() / join_units() / chunk(): split label text into pieces of at
 * most 1,200 characters on sentence/bullet boundaries, sized evenly (no tiny last piece). Unit tests check
 * the output against the Python on real label sections.
 *
 * Differences (none hit on label text): lengths count UTF-16 units, not code points (same for text without
 * emoji); a run of more than 1,200 characters with no space at all is hard-cut instead of looping forever.
 */
object Chunker {
    const val MAX_CHARS = 1200
    private const val SEP = '\u001e'
    private const val BULLET = "•"

    // _SPLIT = (?<=[.;:!?])\s+(?=[A-Z("])|\x1e|\n ; Python's \s on str also matches \x1c-\x1f and \x85
    private val split = Regex("(?<=[.;:!?])[\\s\\x1c-\\x1f\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]+(?=[A-Z(\"])|\\x1e|\\n")

    /** Sentence / bullet pieces (each keeps its own bullet mark). */
    fun units(text: String): List<String> =
        text.split(split).filter { u -> u.trim { it == ' ' || it == SEP }.isNotEmpty() }.map { Prompt.pyStrip(it) }

    /** Bullet items and the first sentence after a list go on new lines; other sentences join with a space. */
    fun joinUnits(us: List<String>): String {
        val out = StringBuilder()
        var prevBullet = false
        for (u in us) {
            if (out.isEmpty()) out.append(u)
            else if (u.startsWith(BULLET) || prevBullet) out.append('\n').append(u)
            else out.append(' ').append(u)
            prevBullet = u.startsWith(BULLET)
        }
        return out.toString()
    }

    // Python s.rfind(sub, 0, end): the last start index i with i + len(sub) <= end, or -1
    private fun rfind(s: String, sub: String, end: Int): Int {
        val start = end - sub.length
        return if (start < 0) -1 else s.lastIndexOf(sub, start)
    }

    fun chunk(text: String, maxChars: Int = MAX_CHARS): List<String> {
        val parts = mutableListOf<String>()
        for (unit in units(text)) {
            var u = unit
            while (u.length > maxChars) {
                var cut = maxOf(rfind(u, "; ", maxChars), rfind(u, ", ", maxChars))
                if (cut < maxChars / 3) cut = rfind(u, " ", maxChars)
                if (cut < 0) cut = maxChars - 1   // no space at all (Python would loop forever)
                parts.add(Prompt.pyStrip(u.substring(0, cut + 1)))
                u = Prompt.pyStrip(u.substring(cut + 1))
            }
            parts.add(u)
        }
        val total = joinUnits(parts).length
        if (total <= maxChars) return if (parts.isNotEmpty()) listOf(joinUnits(parts)) else emptyList()
        val n = (total + maxChars - 1) / maxChars
        val target = total.toDouble() / n
        val out = mutableListOf<String>()
        var cur = mutableListOf<String>()
        for (p in parts) {
            val cand = joinUnits(cur + p)
            if (cur.isNotEmpty() && (cand.length > maxChars || (joinUnits(cur).length >= target && out.size < n - 1))) {
                out.add(joinUnits(cur))
                cur = mutableListOf(p)
            } else {
                cur.add(p)
            }
        }
        if (cur.isNotEmpty()) out.add(joinUnits(cur))
        return out
    }
}
