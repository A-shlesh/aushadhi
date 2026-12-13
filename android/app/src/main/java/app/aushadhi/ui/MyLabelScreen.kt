package app.aushadhi.ui

import android.net.Uri
import androidx.core.net.toUri
import android.graphics.ImageDecoder
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import app.aushadhi.HomeTab
import app.aushadhi.R
import app.aushadhi.amounts
import app.aushadhi.usableEnglish
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.AlertDialog
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import app.aushadhi.AppViewModel
import app.aushadhi.core.Chunker
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Composable
fun MyLabelScreen(vm: AppViewModel, header: @Composable () -> Unit) {
    val au = LocalAu.current
    val draft = vm.draft
    val pieces = remember(draft.text) { if (draft.text.isBlank()) 0 else Chunker.chunk(draft.text.trim()).size }
    val fieldColors = OutlinedTextFieldDefaults.colors(focusedBorderColor = au.action, unfocusedBorderColor = au.divider,
        focusedContainerColor = au.surface, unfocusedContainerColor = au.surface)
    Column(Modifier.fillMaxSize().background(au.surface)) {
        header()
        val uri = draft.scanUri
        var ready by remember(uri) { mutableStateOf(uri == null) }
        var help by remember(uri) { mutableStateOf(false) }
        var clearing by remember { mutableStateOf(false) }
        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp).heightIn(min = 56.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Text(tr(if (uri != null) R.string.review else R.string.own), style = AuType.listTitle, color = au.text,
                modifier = Modifier.weight(1f).semantics { heading() })
            if (draft.occupied) TextButton(onClick = { clearing = true }) { Text(tr(R.string.clear), style = AuType.action) }
        }
        Column(Modifier.weight(1f).imePadding().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)) {
            if (uri != null) {
                Column(Modifier.fillMaxWidth().background(au.field, androidx.compose.foundation.shape.RoundedCornerShape(12.dp)).padding(12.dp)) {
                    ScanThumb(uri.toUri()) { ready = it }
                    Text(tr(R.string.zoom), style = AuType.footer, color = au.secondary)
                    TextButton(onClick = { vm.tab = HomeTab.Scan }) { Text(tr(R.string.retake), style = AuType.action) }
                }
            } else {
                Text(tr(R.string.own_note), style = AuType.footer, color = au.secondary)
                TextButton(onClick = { vm.tab = HomeTab.Scan }) { Text(tr(R.string.scan_title), style = AuType.action) }
            }
            OutlinedTextField(draft.name, vm::editName, Modifier.fillMaxWidth(), singleLine = true,
                label = { Text(tr(R.string.medicine_name), style = AuType.footer) }, textStyle = AuType.search, colors = fieldColors)
            val titles = AppViewModel.SECTION_TITLES.associateWith { tr(sectionLabel(it)) }
            PickerField(tr(R.string.section), tr(sectionLabel(draft.section)), AppViewModel.SECTION_TITLES,
                { titles.getValue(it) }, vm::editSection)
            OutlinedTextField(draft.text, vm::editDraft, Modifier.fillMaxWidth().heightIn(min = 155.dp),
                label = { Text(tr(R.string.english_text), style = AuType.footer) },
                placeholder = { Text(tr(R.string.paste_hint), style = AuType.search) },
                textStyle = AuType.body("en", false), maxLines = 9, colors = fieldColors)
            if (draft.text.isNotBlank() && !usableEnglish(draft.text))
                Text(tr(R.string.short_text), style = AuType.footer, color = au.error)
            if (pieces > 1) Text(tr(R.string.parts_count, pieces), style = AuType.meta, color = au.action)
            if (uri != null) {
                val numbers = remember(draft.text) { amounts(draft.text) }
                Text(tr(R.string.check_units), style = AuType.meta, color = au.caution)
                if (numbers.isNotEmpty()) Text(tr(R.string.numbers) + " · " + numbers.joinToString("  ·  "),
                    style = AuType.meta, color = au.text)
                TextButton(onClick = { help = !help; vm.confirmScan(false) }) { Text(tr(R.string.need_help), style = AuType.action) }
                if (help) Text(tr(R.string.help_note), style = AuType.bodySmall, color = au.secondary)
                Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(draft.checked, enabled = ready, role = Role.Checkbox) {
                    vm.confirmScan(it)
                }, verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(draft.checked, null, Modifier.padding(end = 10.dp), enabled = ready)
                    Text(tr(R.string.verify), style = AuType.action, color = au.text)
                }
            }
            Button(onClick = { vm.startDraft() }, enabled = draft.canExplain && ready,
                modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp)) {
                Text(tr(if (pieces > 1) R.string.explain_part else R.string.explain), style = AuType.action)
            }
            Text(tr(R.string.caution), style = AuType.footer, color = au.secondary)
            Spacer(Modifier.height(24.dp))
        }
        if (clearing) AlertDialog(onDismissRequest = { clearing = false },
            title = { Text(tr(R.string.clear)) }, text = { Text(tr(R.string.replace_note)) },
            confirmButton = { TextButton(onClick = { clearing = false; vm.clearDraft() }) { Text(tr(R.string.clear)) } },
            dismissButton = { TextButton(onClick = { clearing = false }) { Text(tr(R.string.cancel)) } })
    }
}

@Composable
private fun ScanThumb(uri: Uri, onReady: (Boolean) -> Unit) {
    val ctx = LocalContext.current
    var big by remember(uri) { mutableStateOf(false) }
    var failed by remember(uri) { mutableStateOf(false) }
    val bmp by produceState<android.graphics.Bitmap?>(null, uri) {
        value = null
        value = withContext(Dispatchers.IO) {
            runCatching {
                val source = ImageDecoder.createSource(ctx.contentResolver, uri)
                ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
                    val max = maxOf(info.size.width, info.size.height)
                    decoder.setTargetSampleSize((max + 2047) / 2048)
                }
            }.getOrNull()
        }
        failed = value == null
        onReady(!failed)
    }
    if (failed) Text(tr(R.string.missing_photo), color = LocalAu.current.caution)
    bmp?.let { bitmap ->
        Image(bitmap.asImageBitmap(), contentDescription = tr(R.string.zoom),
            contentScale = ContentScale.Fit,
            modifier = Modifier.fillMaxWidth().height(176.dp).clickable { big = true })
        if (big) Dialog(onDismissRequest = { big = false }, properties = DialogProperties(usePlatformDefaultWidth = false)) {
            var zoom by remember { mutableFloatStateOf(1f) }
            var offset by remember { mutableStateOf(Offset.Zero) }
            Box(Modifier.fillMaxSize().background(LocalAu.current.surface)) {
                Image(bitmap.asImageBitmap(), contentDescription = tr(R.string.zoom),
                    contentScale = ContentScale.Fit,
                    modifier = Modifier.fillMaxSize().pointerInput(Unit) {
                        detectTransformGestures { _, pan, change, _ ->
                            zoom = (zoom * change).coerceIn(1f, 6f)
                            val dx = size.width * (zoom - 1) / 2
                            val dy = size.height * (zoom - 1) / 2
                            offset = Offset((offset.x + pan.x).coerceIn(-dx, dx), (offset.y + pan.y).coerceIn(-dy, dy))
                        }
                    }.graphicsLayer {
                        scaleX = zoom; scaleY = zoom
                        translationX = offset.x; translationY = offset.y
                    })
                Button(onClick = { big = false }, modifier = Modifier.align(Alignment.TopEnd).padding(16.dp)) {
                    Text(tr(R.string.close))
                }
            }
        }
    }
}
