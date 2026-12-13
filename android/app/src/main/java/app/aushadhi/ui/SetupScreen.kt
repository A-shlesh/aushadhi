package app.aushadhi.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import app.aushadhi.R
import app.aushadhi.SetupState
import app.aushadhi.data.ModelStore
import app.aushadhi.engine.EngineState

/** First run (or lost access): pick the GGUF with the system picker; check its size and sha256. */
@Composable
fun SetupScreen(setup: SetupState, accessLost: Boolean, engine: EngineState, currentModel: String?, onPick: () -> Unit, onClose: (() -> Unit)?) {
    val au = LocalAu.current
    Column(Modifier.fillMaxSize().background(au.header).windowInsetsPadding(WindowInsets.safeDrawing)
        .verticalScroll(rememberScrollState()).padding(24.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            AuIcon(R.drawable.au_mark, null, au.mark, 28.dp)
            Spacer(Modifier.weight(1f))
            AuIcon(R.drawable.au_offline, tr(R.string.offline), au.mark)
        }
        Text("Aushadhi", style = AuType.brand, color = au.onHeader)
        val localeManager = androidx.compose.ui.platform.LocalContext.current.getSystemService(android.app.LocaleManager::class.java)
        Row(Modifier.fillMaxWidth().background(au.onHeader.copy(alpha = 0.09f), androidx.compose.foundation.shape.RoundedCornerShape(12.dp))) {
            LANGS.forEach { (code, name) ->
                val selected = LocalLanguage.current == code
                TextButton(onClick = { localeManager.applicationLocales = android.os.LocaleList.forLanguageTags(code) },
                    modifier = Modifier.weight(1f).heightIn(min = 48.dp),
                    colors = ButtonDefaults.textButtonColors(containerColor = if (selected) au.mark else androidx.compose.ui.graphics.Color.Transparent)) {
                    Text(name, style = AuType.languageName(code), color = if (selected) au.header else au.onHeader)
                }
            }
        }
        Text(tr(if (accessLost) R.string.moved else R.string.setup), style = AuType.screenTitle, color = au.onHeader)
        Text(tr(R.string.setup_info), style = AuType.bodySmall, color = au.onHeader)
        Text(currentModel ?: ModelStore.KNOWN.first().label, style = AuType.footer, color = au.mark)
        if (setup.step != null || engine is EngineState.Loading) {
            Text(tr(setup.step ?: R.string.preparing) + (setup.progress?.let { "  ${(it * 100).toInt()}%" } ?: ""),
                style = AuType.meta, color = au.onHeader)
            if (setup.progress != null) LinearProgressIndicator(progress = { setup.progress }, Modifier.fillMaxWidth(),
                color = au.mark, trackColor = au.onHeader.copy(alpha = 0.2f))
            else LinearProgressIndicator(Modifier.fillMaxWidth(), color = au.mark)
        } else {
            if (setup.error != null || engine is EngineState.Failed)
                Text(tr(setup.error ?: R.string.model_failed), style = AuType.meta, color = DarkAu.error)
            Button(onClick = onPick, Modifier.fillMaxWidth().heightIn(min = 52.dp),
                colors = ButtonDefaults.buttonColors(containerColor = au.mark, contentColor = au.header)) {
                Text(tr(R.string.choose_model), style = AuType.action)
            }
        }
        if (onClose != null) TextButton(onClick = onClose, modifier = Modifier.fillMaxWidth()) {
            Text(tr(if (engine is EngineState.Ready) R.string.close else R.string.browse_now), style = AuType.action, color = au.onHeader)
        }
        Text(tr(R.string.privacy), style = AuType.footer, color = au.onHeader.copy(alpha = 0.85f))
    }
}
