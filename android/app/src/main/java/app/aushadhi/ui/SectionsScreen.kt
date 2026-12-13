package app.aushadhi.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import app.aushadhi.R
import app.aushadhi.data.Medicine
import app.aushadhi.displayName

/** Surface-coloured 56 dp toolbar with Back and a title. */
@Composable
fun SurfaceToolbar(title: String, onBack: () -> Unit, onOverflow: (Boolean) -> Unit = {}, actions: @Composable () -> Unit = {}) {
    val au = LocalAu.current
    val back = tr(R.string.back)
    Column(Modifier.fillMaxWidth().background(au.surface).windowInsetsPadding(WindowInsets.statusBars)) {
        Row(Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(56.dp).clickable(role = Role.Button) { onBack() }.semantics { contentDescription = back },
                contentAlignment = Alignment.Center) { AuIcon(R.drawable.au_back, null, au.text, 24.dp) }
            Text(title, style = AuType.appBar, color = au.text, maxLines = 1,
                overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                onTextLayout = { onOverflow(it.hasVisualOverflow) },
                modifier = Modifier.weight(1f).semantics { heading() })
            actions()
        }
        Divider()
    }
}

@Composable
fun SectionsScreen(m: Medicine, onBack: () -> Unit, onOpen: (sectionKey: String) -> Unit) {
    val au = LocalAu.current
    val (_, alias) = displayName(m)
    val native = app.aushadhi.localName(m.id, LocalLanguage.current)
    Column(Modifier.fillMaxSize().background(au.surface)) {
        SurfaceToolbar(tr(R.string.directory), onBack) { AppLanguage() }
        LazyColumn(Modifier.weight(1f).windowInsetsPadding(WindowInsets.navigationBars)) {
            item {
                Column(Modifier.padding(start = 20.dp, end = 20.dp, top = 20.dp, bottom = 8.dp)) {
                    Text(m.nameIn, style = AuType.screenTitle.copy(fontFamily = Manrope), color = au.text, modifier = Modifier.semantics { heading() })
                    if (native != null) Text(native, style = AuType.medicine, color = au.secondary)
                    if (alias != null && !m.nameIn.contains(alias, true)) Text(alias, style = AuType.alias, color = au.secondary, modifier = Modifier.padding(top = 4.dp))
                    Text(listOf(tr(R.string.us_label), tr(if (m.rxOtc == "OTC") R.string.otc else R.string.rx),
                        routeLabel(m.route)?.let { tr(it) } ?: m.route).joinToString(" · "),
                        style = AuType.footer, color = au.secondary, modifier = Modifier.padding(top = 8.dp))
                    Spacer(Modifier.height(8.dp))
                }
                Divider()
            }
            items(m.sections, key = { it.key }) { s ->
                val boxed = s.key == "boxed_warning"
                Row(
                    Modifier.fillMaxWidth().heightIn(min = 56.dp).clickable(role = Role.Button) { onOpen(s.key) }
                        .padding(start = 20.dp, end = 18.dp, top = 12.dp, bottom = 12.dp).semantics(mergeDescendants = true) {},
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    if (boxed) {
                        Box(Modifier.width(3.dp).height(36.dp).background(au.caution))
                        Spacer(Modifier.width(12.dp))
                    }
                    Column(Modifier.weight(1f)) {
                        Text(tr(sectionLabel(s.title)), style = AuType.medicine, color = if (boxed) au.caution else au.text)
                        val sub = listOfNotNull(
                            if (s.chunks.size > 1) tr(R.string.parts_count, s.chunks.size) else null,
                        ).joinToString(" · ")
                        if (sub.isNotEmpty()) Text(sub, style = AuType.alias, color = au.secondary)
                    }
                    AuIcon(R.drawable.au_next, null, au.secondary, 20.dp)
                }
                Divider(modifier = Modifier.padding(start = 20.dp))
            }
        }
    }
}
