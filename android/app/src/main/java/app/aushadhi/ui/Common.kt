package app.aushadhi.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import app.aushadhi.R

// Canonical English section names stay in prompts and stored drafts.
fun sectionLabel(title: String): Int = when (title) {
    "Boxed warning" -> R.string.section_boxed_warning
    "Uses" -> R.string.section_uses
    "Purpose" -> R.string.section_purpose
    "Dosage" -> R.string.section_dosage
    "Directions" -> R.string.section_directions
    "Who should not take it" -> R.string.section_contraindications
    "Do not use" -> R.string.section_do_not_use
    "Warnings and precautions" -> R.string.section_warnings
    "Warnings" -> R.string.section_otc_warnings
    "Ask a doctor before use" -> R.string.section_ask_doctor
    "Ask a doctor or pharmacist before use" -> R.string.section_ask_doctor_or_pharmacist
    "When using this product" -> R.string.section_when_using
    "Stop use and ask a doctor" -> R.string.section_stop_use
    "Side effects" -> R.string.section_side_effects
    "Pregnancy" -> R.string.section_pregnancy
    "Pregnancy or breast-feeding" -> R.string.section_pregnancy_breastfeeding
    "Use in children" -> R.string.section_children
    "Overdose" -> R.string.section_overdose
    else -> R.string.section_generic
}

fun routeLabel(route: String) = when (route) {
    "TOPICAL" -> R.string.topical
    "OPHTHALMIC" -> R.string.eye
    "RESPIRATORY (INHALATION)" -> R.string.inhale
    "NASAL" -> R.string.nasal
    "VAGINAL" -> R.string.vaginal
    "ORAL" -> R.string.oral
    else -> null
}

@Composable
fun tr(id: Int, vararg args: Any) = if (args.isEmpty()) androidx.compose.ui.res.stringResource(id)
    else androidx.compose.ui.res.stringResource(id, *args)

@Composable
fun AppLanguage(tint: Color = LocalAu.current.action) {
    val locale = LocalLanguage.current
    val context = androidx.compose.ui.platform.LocalContext.current
    LanguageControl(locale, { code ->
        val manager = context.getSystemService(android.app.LocaleManager::class.java)
        manager.applicationLocales = android.os.LocaleList.forLanguageTags(code)
    }, tint, includeDefault = true)
}

@Composable
fun AuIcon(res: Int, description: String?, tint: Color, size: Dp = 22.dp, modifier: Modifier = Modifier) =
    Icon(painterResource(res), contentDescription = description, tint = tint, modifier = modifier.size(size))

@Composable
fun Divider(color: Color = LocalAu.current.divider, modifier: Modifier = Modifier) =
    Box(modifier.fillMaxWidth().height(0.67.dp).background(color))

/** Reserve room for the main actions when text is large relative to the window. */
@Composable
internal fun compactControls(): Boolean {
    val widthPx = LocalWindowInfo.current.containerSize.width
    return with(LocalDensity.current) { widthPx.toDp().value < 304f * fontScale }
}

@Composable
fun LanguageControl(lang: String, onChoose: (String) -> Unit, tint: Color = LocalAu.current.action, includeDefault: Boolean = false, label: String? = null) {
    val description = (label ?: tr(R.string.language)) + ", " + langLabel(lang)
    var open by remember { mutableStateOf(false) }
    Box {
        Row(
            Modifier.heightIn(min = 48.dp).clickable(role = Role.DropdownList) { open = true }.padding(horizontal = 8.dp)
                .semantics { contentDescription = description },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (!compactControls()) {
                AuIcon(R.drawable.au_language, null, tint, 20.dp)
                Spacer(Modifier.width(8.dp))
            }
            Text(langLabel(lang), style = AuType.languageName(lang), color = tint)
            Spacer(Modifier.width(6.dp))
            AuIcon(R.drawable.au_expand, null, tint, 18.dp)
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            if (label != null) DropdownMenuItem(text = { Text(label, style = AuType.footer) }, onClick = {}, enabled = false)
            if (includeDefault) DropdownMenuItem(text = { Text(tr(R.string.system), style = AuType.search) },
                onClick = { open = false; onChoose("") })
            LANGS.forEach { (code, label) ->
                DropdownMenuItem(text = { Text(label, style = AuType.languageName(code, AuType.search.fontSize)) },
                    onClick = { open = false; onChoose(code) })
            }
        }
    }
}

/** A plain picker field (8 dp corners, quiet fill). */
@Composable
fun <T> PickerField(label: String, value: String, options: List<T>, optionLabel: (T) -> String, onPick: (T) -> Unit, modifier: Modifier = Modifier) {
    val au = LocalAu.current
    var open by remember { mutableStateOf(false) }
    Box(modifier) {
        Row(
            Modifier.fillMaxWidth().heightIn(min = 48.dp)
                .background(au.field, androidx.compose.foundation.shape.RoundedCornerShape(8.dp))
                .clickable(role = Role.DropdownList) { open = true }.padding(horizontal = 14.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            androidx.compose.foundation.layout.Column(Modifier.weight(1f)) {
                Text(label, style = AuType.footer, color = au.secondary)
                Text(value, style = AuType.medicine, color = au.text)
            }
            AuIcon(R.drawable.au_expand, null, au.secondary, 18.dp)
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            options.forEach { o -> DropdownMenuItem(text = { Text(optionLabel(o), style = AuType.search) }, onClick = { open = false; onPick(o) }) }
        }
    }
}

fun formatSeconds(ms: Long): String = if (ms < 60_000) "${ms / 1000} s" else "${ms / 60_000} min ${(ms / 1000) % 60} s"
