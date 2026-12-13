package app.aushadhi.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.sp
import app.aushadhi.R

/** Colours from docs/ui-handoff/tokens.json. Explicit brand colours: no dynamic wallpaper colour. */
@Immutable
data class AuColors(
    val header: Color, val onHeader: Color, val mark: Color, val surface: Color, val text: Color,
    val secondary: Color, val divider: Color, val action: Color, val onAction: Color, val field: Color,
    val caution: Color, val error: Color, val dark: Boolean,
)

val LightAu = AuColors(
    header = Color(0xFF213752), onHeader = Color.White, mark = Color(0xFF90D8EC), surface = Color(0xFFFEFEFF),
    text = Color(0xFF192633), secondary = Color(0xFF596470), divider = Color(0xFFE0E3E6), action = Color(0xFF335A82),
    onAction = Color.White, field = Color(0xFFEDF2F7), caution = Color(0xFF884400), error = Color(0xFFA32B2B), dark = false,
)
val DarkAu = AuColors(
    header = Color(0xFF213752), onHeader = Color.White, mark = Color(0xFF90D8EC), surface = Color(0xFF121B26),
    text = Color(0xFFF6F6FA), secondary = Color(0xFFBCC7D3), divider = Color(0xFF344151), action = Color(0xFF9FC9EF),
    onAction = Color(0xFF121B26), field = Color(0xFF223042), caution = Color(0xFFFFD28A), error = Color(0xFFFFB4AB), dark = true,
)

val LocalAu = staticCompositionLocalOf { LightAu }

// Bundled variable fonts; each weight registered with its real wght axis value (no synthesized bold).
@OptIn(androidx.compose.ui.text.ExperimentalTextApi::class)
private fun variable(res: Int, vararg weights: Int) = FontFamily(weights.map { w ->
    Font(res, FontWeight(w), variationSettings = FontVariation.Settings(FontVariation.weight(w)))
})

val Manrope = variable(R.font.manrope, 400, 600, 700)
val SourceSans = variable(R.font.sourcesans3, 400, 600, 700)
val NotoKannada = variable(R.font.notosanskannada, 400, 600, 700)
val NotoDevanagari = variable(R.font.notosansdevanagari, 400, 600, 700)

private fun style(f: FontFamily, w: Int, size: Float, line: Float) =
    TextStyle(fontFamily = f, fontWeight = FontWeight(w), fontSize = size.sp, lineHeight = line.sp)

/** Type roles from tokens.json (sizes in sp). */
val LocalLanguage = staticCompositionLocalOf { "en" }

@Composable
private fun scriptStyle(f: FontFamily, w: Int, size: Float, line: Float) = when (LocalLanguage.current) {
    "kn" -> style(NotoKannada, w, size, maxOf(line, size * 1.64f))
    "hi" -> style(NotoDevanagari, w, size, maxOf(line, size * 1.52f))
    else -> style(f, w, size, line)
}

object AuType {
    val brand = style(Manrope, 700, 24f, 32f)
    val screenTitle: TextStyle @Composable get() = scriptStyle(Manrope, 700, 28f, 36f)
    val listTitle: TextStyle @Composable get() = scriptStyle(Manrope, 700, 19f, 26f)
    val appBar: TextStyle @Composable get() = scriptStyle(Manrope, 700, 18f, 24f)
    val tab: TextStyle @Composable get() = scriptStyle(Manrope, 600, 15f, 22f)
    val language: TextStyle @Composable get() = scriptStyle(Manrope, 600, 14f, 20f)
    val index: TextStyle @Composable get() = scriptStyle(Manrope, 700, 14f, 20f)
    val search: TextStyle @Composable get() = scriptStyle(SourceSans, 400, 17f, 24f)
    val medicine: TextStyle @Composable get() = scriptStyle(SourceSans, 600, 17f, 22f)
    val alias: TextStyle @Composable get() = scriptStyle(SourceSans, 400, 15f, 20f)
    val action: TextStyle @Composable get() = scriptStyle(SourceSans, 600, 16f, 22f)
    val nav: TextStyle @Composable get() = scriptStyle(SourceSans, 600, 13.5f, 18f)
    val meta: TextStyle @Composable get() = scriptStyle(SourceSans, 600, 15f, 20f)
    val footer: TextStyle @Composable get() = scriptStyle(SourceSans, 400, 14.5f, 20f)
    val bodySmall: TextStyle @Composable get() = scriptStyle(SourceSans, 400, 16f, 23f)

    /** Reading text for an output language; [large] is the Aa reading size. */
    fun body(lang: String, large: Boolean): TextStyle = when (lang) {
        "kn" -> if (large) style(NotoKannada, 400, 21f, 40f) else style(NotoKannada, 400, 17f, 32f)
        "hi" -> if (large) style(NotoDevanagari, 400, 22f, 38f) else style(NotoDevanagari, 400, 18f, 31f)
        else -> if (large) style(SourceSans, 400, 22f, 33f) else style(SourceSans, 400, 19f, 28f)
    }

    /** Language names in their own script font. */
    @Composable
    fun languageName(lang: String, size: TextUnit = 14.sp): TextStyle = when (lang) {
        "kn" -> TextStyle(fontFamily = NotoKannada, fontWeight = FontWeight(600), fontSize = size)
        "hi" -> TextStyle(fontFamily = NotoDevanagari, fontWeight = FontWeight(600), fontSize = size)
        else -> style(Manrope, 600, 14f, 22f).copy(fontSize = size)
    }
}

val LANGS = listOf("en" to "English", "kn" to "ಕನ್ನಡ", "hi" to "हिन्दी")
fun langLabel(code: String) = LANGS.firstOrNull { it.first == code }?.second ?: "English"

@Composable
fun AushadhiTheme(dark: Boolean, content: @Composable () -> Unit) {
    val au = if (dark) DarkAu else LightAu
    val scheme = if (dark) darkColorScheme(
        primary = au.action, onPrimary = au.onAction, background = au.surface, onBackground = au.text,
        surface = au.surface, onSurface = au.text, onSurfaceVariant = au.secondary, outline = au.divider,
        outlineVariant = au.divider, surfaceVariant = au.field, surfaceContainer = au.surface,
        surfaceContainerHigh = au.field, surfaceContainerLow = au.surface, error = au.error,
    ) else lightColorScheme(
        primary = au.action, onPrimary = au.onAction, background = au.surface, onBackground = au.text,
        surface = au.surface, onSurface = au.text, onSurfaceVariant = au.secondary, outline = au.divider,
        outlineVariant = au.divider, surfaceVariant = au.field, surfaceContainer = au.surface,
        surfaceContainerHigh = au.field, surfaceContainerLow = au.surface, error = au.error,
    )
    CompositionLocalProvider(LocalAu provides au) {
        MaterialTheme(colorScheme = scheme, content = content)
    }
}
