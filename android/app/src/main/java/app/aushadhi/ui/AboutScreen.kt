package app.aushadhi.ui

import app.aushadhi.R

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

@Composable
fun AboutScreen(modelLabel: String?, onBack: () -> Unit) {
    val au = LocalAu.current
    Column(Modifier.fillMaxSize().background(au.surface)) {
        SurfaceToolbar(tr(R.string.about), onBack) { AppLanguage() }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).windowInsetsPadding(WindowInsets.navigationBars)
            .padding(20.dp), verticalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(12.dp)) {
            Text("Aushadhi", style = AuType.brand, color = au.text)
            Text(tr(R.string.about_intro), style = AuType.bodySmall, color = au.text)
            Text(tr(R.string.caution), style = AuType.meta, color = au.caution)
            Text(tr(R.string.about_work), style = AuType.bodySmall, color = au.text)
            Text(tr(R.string.us_note), style = AuType.footer, color = au.secondary)
            Text(tr(R.string.about_limits), style = AuType.bodySmall, color = au.text)
            Text(tr(R.string.evaluation), style = AuType.listTitle, color = au.text)
            Text(tr(R.string.evaluation_note), style = AuType.footer, color = au.secondary)
            val labels = tr(R.string.metrics).split(';')
            Table(tr(R.string.metric), tr(R.string.base_name), "Aushadhi",
                AboutContent.results.mapIndexed { i, r -> r.copy(metric = labels[i]) })
            Text(tr(R.string.pref), style = AuType.listTitle, color = au.text)
            Text(tr(R.string.pref_note), style = AuType.footer, color = au.secondary)
            Table(tr(R.string.language), "", tr(R.string.win),
                AboutContent.preference.mapIndexed { i, r -> r.copy(metric = LANGS.getOrNull(i)?.second ?: tr(R.string.all)) }, false)
            Text(tr(R.string.credits), style = AuType.listTitle, color = au.text)
            Text("Qwen3.5 4B · LoRA · Adaption AutoScientist · Adaptive Data · llama.cpp (MIT) · Google ML Kit · openFDA · NLEM 2022",
                style = AuType.footer, color = au.secondary)
            Text("Manrope · Source Sans 3 · Noto Sans Kannada · Noto Sans Devanagari (SIL OFL) · Lucide (ISC)",
                style = AuType.footer, color = au.secondary)
            Text("Kannada speech: Swanada (MIT) and Ninada (CC BY 4.0) by Hemanth HM, with voice data from AI4Bharat Rasa and IISc SPIRE Lab SYSPIN · ONNX Runtime (MIT) · Prepared example audio: ElevenLabs",
                style = AuType.footer, color = au.secondary)
            if (modelLabel != null) Text(modelLabel, style = AuType.footer, color = au.secondary)
            Text(tr(R.string.privacy), style = AuType.footer, color = au.secondary)
            Text(tr(R.string.mic_privacy), style = AuType.footer, color = au.secondary)
        }
    }
}

@Composable
private fun Table(h1: String, h2: String, h3: String, rows: List<ResultRow>, showBase: Boolean = true) {
    val au = LocalAu.current
    Column(Modifier.fillMaxWidth()) {
        Row(Modifier.fillMaxWidth().padding(vertical = 6.dp)) {
            Text(h1, style = AuType.meta, color = au.secondary, modifier = Modifier.weight(1f))
            if (showBase) Text(h2, style = AuType.meta, color = au.secondary, modifier = Modifier.width(64.dp), textAlign = TextAlign.End)
            Text(h3, style = AuType.meta, color = au.secondary, modifier = Modifier.width(80.dp), textAlign = TextAlign.End)
        }
        Divider()
        rows.forEach { r ->
            Row(Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
                Text(r.metric, style = AuType.footer, color = au.text, modifier = Modifier.weight(1f))
                if (showBase) Text(r.base, style = AuType.footer, color = au.secondary, modifier = Modifier.width(64.dp), textAlign = TextAlign.End)
                Text(r.ours, style = AuType.meta, color = au.text, modifier = Modifier.width(80.dp), textAlign = TextAlign.End)
            }
            Divider()
        }
    }
}
