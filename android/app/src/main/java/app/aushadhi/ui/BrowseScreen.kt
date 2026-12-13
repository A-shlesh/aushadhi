package app.aushadhi.ui

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.Icon
import androidx.compose.runtime.LaunchedEffect
import app.aushadhi.MedicineIndex
import app.aushadhi.localName
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import app.aushadhi.R
import app.aushadhi.ThemeMode
import app.aushadhi.data.Medicine
import app.aushadhi.displayName
import app.aushadhi.engine.EngineState
import androidx.compose.material3.LinearProgressIndicator

/** Brand header: slash + wordmark, Offline, theme/menu. Solid Ink, under the status bar. */
@Composable
fun BrandHeader(
    themeMode: ThemeMode, onTheme: (ThemeMode) -> Unit,
    onAbout: () -> Unit, onModel: () -> Unit, onEngineCheck: (() -> Unit)?,
    content: @Composable () -> Unit = {},
) {
    val au = LocalAu.current
    Column(Modifier.fillMaxWidth().background(au.header).windowInsetsPadding(WindowInsets.statusBars)) {
        Row(Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(start = 16.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            AuIcon(R.drawable.au_mark, null, au.mark, 24.dp)
            Spacer(Modifier.width(10.dp))
            Text("Aushadhi", style = AuType.brand, color = au.onHeader, modifier = Modifier.weight(1f).semantics { heading() })
            AppLanguage(au.onHeader)
            val settings = tr(R.string.settings)
            var menu by remember { mutableStateOf(false) }
            Box {
                Box(Modifier.size(48.dp).clickable(role = Role.Button) { menu = true }
                    .semantics { contentDescription = settings }, contentAlignment = Alignment.Center) {
                    Icon(Icons.Default.MoreVert, settings, tint = au.onHeader)
                }
                DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                    ThemeMode.entries.forEach { m ->
                        DropdownMenuItem(leadingIcon = {
                            AuIcon(when (m) {
                                ThemeMode.System -> R.drawable.au_mark
                                ThemeMode.Light -> R.drawable.au_sun
                                ThemeMode.Dark -> R.drawable.au_moon
                            }, null, au.action)
                        }, text = { Text((if (m == themeMode) "✓  " else "") + when (m) {
                            ThemeMode.System -> tr(R.string.system); ThemeMode.Light -> tr(R.string.light); ThemeMode.Dark -> tr(R.string.dark) }, style = AuType.search) },
                            onClick = { menu = false; onTheme(m) })
                    }
                    Divider()
                    DropdownMenuItem(text = { Text(tr(R.string.about), style = AuType.search) }, onClick = { menu = false; onAbout() })
                    DropdownMenuItem(text = { Text(tr(R.string.model), style = AuType.search) }, onClick = { menu = false; onModel() })
                    if (onEngineCheck != null)
                        DropdownMenuItem(text = { Text(tr(R.string.engine_check), style = AuType.search) }, onClick = { menu = false; onEngineCheck() })
                }
            }
        }
        content()
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
fun BrowseScreen(
    medicines: List<Medicine>, query: String, onQuery: (String) -> Unit, lang: String,
    engine: EngineState, listState: LazyListState, onOpen: (Medicine) -> Unit, onScan: () -> Unit,
    header: @Composable (@Composable () -> Unit) -> Unit,
) {
    val au = LocalAu.current
    val index = remember(medicines) { MedicineIndex(medicines) }
    val match = remember(index, query) { index.find(query) }
    val shown = match.items
    var previous by androidx.compose.runtime.saveable.rememberSaveable { mutableStateOf(query) }
    LaunchedEffect(query) { if (query != previous) { previous = query; listState.scrollToItem(0) } }
    Column(Modifier.fillMaxSize().background(au.surface)) {
        header {
            Box(Modifier.padding(start = 16.dp, end = 16.dp, bottom = 16.dp)) {
                SearchField(query, onQuery)
            }
            if (engine is EngineState.Loading) {
                val stage = when (engine.step) {
                    EngineState.Stage.OPENING -> R.string.opening_file
                    EngineState.Stage.LOADING -> R.string.loading_model
                    EngineState.Stage.PREFIX -> R.string.loading_rules
                }
                Text(tr(stage), style = AuType.meta, color = au.onHeader,
                    modifier = Modifier.padding(start = 18.dp, end = 18.dp, bottom = 10.dp))
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth().height(3.dp), color = au.mark)
            }
        }
        Row(Modifier.fillMaxWidth().heightIn(min = 56.dp).padding(start = 18.dp, end = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Row(Modifier.weight(1f).padding(end = 8.dp).semantics(mergeDescendants = true) { heading() },
                verticalAlignment = Alignment.CenterVertically) {
                Text(tr(when {
                    match.approximate -> R.string.similar
                    query.isBlank() -> R.string.directory
                    else -> R.string.results
                }), style = AuType.listTitle, color = au.text, modifier = Modifier.weight(1f, fill = false))
                Spacer(Modifier.width(8.dp))
                Text(shown.size.toString(), maxLines = 1, style = AuType.meta, color = au.action,
                    modifier = Modifier.background(au.field, RoundedCornerShape(8.dp)).padding(horizontal = 8.dp, vertical = 3.dp))
            }
            AuIcon(R.drawable.au_offline, null, au.secondary, 17.dp)
            val state = when (engine) {
                is EngineState.Ready -> if (query.isBlank()) R.string.ready_offline else R.string.offline
                EngineState.Busy -> R.string.model_busy
                else -> R.string.offline
            }
            Text(tr(state), style = AuType.meta, color = au.secondary, modifier = Modifier.padding(horizontal = 8.dp))
        }
        if (match.approximate) Text(tr(R.string.check_spelling), color = au.secondary, style = AuType.footer,
            modifier = Modifier.padding(start = 18.dp, end = 18.dp, bottom = 10.dp))
        Divider()
        if (shown.isEmpty() && medicines.isNotEmpty()) {
            Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).padding(24.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(tr(R.string.no_match), style = AuType.listTitle, color = au.text)
                Text(tr(R.string.check_pack), style = AuType.bodySmall, color = au.secondary)
                TextButton(onClick = onScan) { Text(tr(R.string.scan_title), style = AuType.action) }
                TextButton(onClick = { onQuery("") }) { Text(tr(R.string.clear), style = AuType.action) }
            }
        }
        LazyColumn(Modifier.weight(1f).fillMaxWidth(), state = listState) {
            items(shown, key = { it.id }) { m ->
                MedicineRow(m, onOpen, lang)
                Divider(modifier = Modifier.padding(horizontal = 18.dp))
            }
        }
    }
}

@Composable
private fun SearchField(query: String, onQuery: (String) -> Unit) {
    val au = LocalAu.current
    val search = tr(R.string.search)
    val bg = if (au.dark) au.field else androidx.compose.ui.graphics.Color.White
    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).background(bg, RoundedCornerShape(8.dp)).padding(start = 14.dp, end = 4.dp),
        verticalAlignment = Alignment.CenterVertically) {
        AuIcon(R.drawable.au_search, null, au.secondary, 20.dp)
        Spacer(Modifier.width(12.dp))
        Box(Modifier.weight(1f).padding(vertical = 12.dp)) {
            if (query.isEmpty()) Text(search, style = AuType.search, color = au.secondary)
            BasicTextField(query, onQuery, singleLine = true, textStyle = AuType.search.copy(color = au.text),
                cursorBrush = SolidColor(au.action), keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                modifier = Modifier.fillMaxWidth().semantics { contentDescription = search })
        }
        if (query.isNotEmpty()) {
            TextButton(onClick = { onQuery("") }) { Text(tr(R.string.clear), style = AuType.action, color = au.action) }
        }
    }
}

@Composable
private fun MedicineRow(m: Medicine, onOpen: (Medicine) -> Unit, lang: String) {
    val au = LocalAu.current
    val (_, alias) = displayName(m)
    val native = localName(m.id, lang)
    val open = tr(R.string.choose_section)
    Row(
        Modifier.fillMaxWidth().heightIn(min = if (alias != null) 74.dp else 56.dp)
            .clickable(role = Role.Button, onClickLabel = open) { onOpen(m) }
            .padding(start = 18.dp, end = 18.dp, top = 10.dp, bottom = 10.dp)
            .semantics(mergeDescendants = true) {},
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(m.nameIn, style = AuType.medicine.copy(fontFamily = SourceSans), color = au.text)
            if (native != null) Text(native, style = AuType.alias, color = au.secondary)
            if (alias != null && !m.nameIn.contains(alias, true)) Text(alias, style = AuType.alias, color = au.secondary, modifier = Modifier.padding(top = 2.dp))
        }
        AuIcon(R.drawable.au_next, null, au.secondary, 20.dp)
    }
}
