package app.aushadhi.ui

import android.Manifest
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.width
import androidx.compose.material3.AlertDialog
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import app.aushadhi.usableEnglish
import android.content.Context
import android.content.pm.PackageManager
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import app.aushadhi.R
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import kotlinx.coroutines.launch
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.isActive
import kotlinx.coroutines.suspendCancellableCoroutine
import java.io.File
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/**
 * On-device OCR with Google ML Kit Text Recognition v2, bundled Latin model (no download, works offline).
 * English packaging only: ML Kit has no Kannada model.
 */
object Ocr {
    suspend fun read(context: Context, uri: Uri): String = withContext(Dispatchers.IO) {
        val image = InputImage.fromFilePath(context, uri)
        val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
        try {
            suspendCancellableCoroutine { cont ->
                recognizer.process(image)
                    .addOnSuccessListener { r ->
                        val text = r.textBlocks.joinToString("\n") { b -> b.lines.joinToString(" ") { it.text } }
                        cont.resume(text.trim())
                    }
                    .addOnFailureListener { cont.resumeWithException(it) }
                    .addOnCanceledListener { cont.cancel() }
            }
        } finally {
            recognizer.close()
        }
    }
}

@Composable
fun ScanScreen(hasDraft: Boolean, onText: (text: String, image: Uri) -> Unit, onPaste: () -> Unit, onClose: () -> Unit) {
    val au = LocalAu.current
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var camera by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var image by remember { mutableStateOf<Bitmap?>(null) }
    var crop by remember { mutableStateOf(Rect(0f, 0f, 1f, 1f)) }
    var error by remember { mutableStateOf<Int?>(null) }
    var replacing by remember { mutableStateOf(false) }
    var paste by remember { mutableStateOf(false) }
    val askCamera = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { ok ->
        camera = ok
        error = if (ok) null else R.string.permission
    }
    val capture = remember { ImageCapture.Builder().setCaptureMode(ImageCapture.CAPTURE_MODE_MAXIMIZE_QUALITY).build() }

    fun prepare(uri: Uri, captured: File? = null) = scope.launch {
        busy = true
        error = null
        try {
            image = withContext(Dispatchers.IO) {
                ImageDecoder.decodeBitmap(ImageDecoder.createSource(ctx.contentResolver, uri)) { decoder, info, _ ->
                    decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
                    decoder.setTargetSampleSize((maxOf(info.size.width, info.size.height) + 2559) / 2560)
                }
            }
            crop = Rect(0f, 0f, 1f, 1f)
        } catch (e: CancellationException) { throw e }
        catch (_: Exception) { error = R.string.ocr_error }
        finally {
            captured?.delete()
            camera = false
            busy = false
        }
    }
    val gallery = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> if (uri != null) prepare(uri) }

    fun recognise(bitmap: Bitmap) {
        if (busy) return
        busy = true
        val bounds = crop
        val file = File(ctx.cacheDir, "au-scan-${java.util.UUID.randomUUID()}.jpg")
        scope.launch {
            var keep = false
            try {
                withContext(Dispatchers.IO) {
                    val w = bitmap.width
                    val h = bitmap.height
                    val left = (bounds.left * w).toInt()
                    val top = (bounds.top * h).toInt()
                    val selected = Bitmap.createBitmap(bitmap, left, top,
                        ((bounds.right * w).toInt() - left).coerceAtLeast(1),
                        ((bounds.bottom * h).toInt() - top).coerceAtLeast(1))
                    file.outputStream().use { check(selected.compress(Bitmap.CompressFormat.JPEG, 97, it)) }
                }
                val uri = Uri.fromFile(file)
                val text = Ocr.read(ctx, uri)
                if (usableEnglish(text)) {
                    onText(text, uri)
                    keep = true
                } else error = R.string.ocr_error
            } catch (e: CancellationException) { throw e }
            catch (_: Exception) { error = R.string.ocr_error }
            finally {
                if (!keep) file.delete()
                busy = false
            }
        }
    }

    fun reset() { camera = false; image = null; error = null }
    BackHandler(enabled = camera || image != null || busy) { if (!busy) reset() }
    val photo = image
    val ink = au.header
    Box(Modifier.fillMaxSize().background(if (camera || photo != null) Color.Black else ink)) {
        if (camera) CameraPreview(capture) { camera = false; error = R.string.permission }
        Column(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing)) {
            Row(Modifier.fillMaxWidth().background(if (camera) Color.Black.copy(alpha = 0.7f) else Color.Transparent)
                .padding(horizontal = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                TextButton(enabled = !busy, onClick = { if (camera || photo != null) reset() else onClose() }) {
                    Text(tr(R.string.close), style = AuType.action, color = Color.White)
                }
                Spacer(Modifier.weight(1f))
                AppLanguage(Color.White)
            }
            when {
                busy -> Box(Modifier.fillMaxWidth().weight(1f).background(Color.Black.copy(alpha = .75f)), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        CircularProgressIndicator(color = au.mark)
                        Text(tr(R.string.reading), style = AuType.meta, color = Color.White, modifier = Modifier.padding(12.dp))
                    }
                }
                photo != null -> {
                    Text(tr(R.string.crop_hint), style = AuType.footer, color = Color.White, modifier = Modifier.padding(horizontal = 18.dp))
                    Box(Modifier.fillMaxWidth().weight(1f).padding(18.dp), contentAlignment = Alignment.Center) {
                        CropFrame(photo, crop) { crop = it }
                    }
                    error?.let { Text(tr(it), style = AuType.footer, color = DarkAu.error, modifier = Modifier.padding(horizontal = 16.dp)) }
                    Button(modifier = Modifier.fillMaxWidth().padding(16.dp).heightIn(min = 50.dp),
                        onClick = { if (hasDraft) { paste = false; replacing = true } else recognise(photo) },
                        colors = ButtonDefaults.buttonColors(containerColor = au.mark, contentColor = ink)) {
                        Text(tr(R.string.read_photo), style = AuType.action)
                    }
                }
                camera -> {
                    Text(tr(R.string.scan_hint), style = AuType.footer, color = Color.White,
                        modifier = Modifier.fillMaxWidth().background(Color.Black.copy(alpha = .7f)).padding(14.dp))
                    Spacer(Modifier.weight(1f))
                    val take = tr(R.string.photo)
                    Box(Modifier.fillMaxWidth().background(Color.Black.copy(alpha = .6f)).padding(16.dp), contentAlignment = Alignment.Center) {
                        Box(Modifier.size(76.dp).border(4.dp, Color.White, CircleShape).padding(8.dp).background(Color.White, CircleShape)
                            .clickable(role = Role.Button) {
                                if (busy) return@clickable
                                busy = true
                                val file = File(ctx.cacheDir, "au-scan-${java.util.UUID.randomUUID()}.jpg")
                                try {
                                    capture.takePicture(ImageCapture.OutputFileOptions.Builder(file).build(), ContextCompat.getMainExecutor(ctx),
                                        object : ImageCapture.OnImageSavedCallback {
                                            override fun onImageSaved(o: ImageCapture.OutputFileResults) {
                                                if (scope.isActive) prepare(Uri.fromFile(file), file) else file.delete()
                                            }
                                            override fun onError(e: ImageCaptureException) {
                                                file.delete()
                                                camera = false
                                                busy = false
                                                error = R.string.permission
                                            }
                                        })
                                } catch (_: Exception) {
                                    file.delete()
                                    camera = false
                                    busy = false
                                    error = R.string.permission
                                }
                            }.semantics { contentDescription = take })
                    }
                }
                else -> Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(24.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp)) {
                    AuIcon(R.drawable.au_scan, null, au.mark, 52.dp)
                    Text(tr(R.string.scan_title), style = AuType.screenTitle, color = Color.White)
                    Text(tr(R.string.scan_english), style = AuType.appBar, color = au.mark)
                    Text(tr(R.string.scan_hint), style = AuType.bodySmall, color = Color.White)
                    error?.let { Text(tr(it), style = AuType.meta, color = DarkAu.error) }
                    Button(onClick = {
                        if (ContextCompat.checkSelfPermission(ctx, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED)
                            camera = true else askCamera.launch(Manifest.permission.CAMERA)
                    }, modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = au.mark, contentColor = ink)) {
                        Text(tr(R.string.camera), style = AuType.action)
                    }
                    Button(onClick = { gallery.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) },
                        modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                        colors = ButtonDefaults.buttonColors(containerColor = Color.White.copy(alpha = .13f), contentColor = Color.White)) {
                        Text(tr(R.string.gallery), style = AuType.action)
                    }
                    TextButton(onClick = { if (hasDraft) { paste = true; replacing = true } else onPaste() },
                        modifier = Modifier.fillMaxWidth()) { Text(tr(R.string.paste), style = AuType.action, color = Color.White) }
                    Text(tr(R.string.privacy), style = AuType.footer, color = Color.White.copy(alpha = .85f))
                }
            }
        }
    }
    if (replacing) AlertDialog(onDismissRequest = { replacing = false },
        title = { Text(tr(R.string.replace), style = AuType.appBar) }, text = { Text(tr(R.string.replace_note)) },
        confirmButton = { TextButton(onClick = {
            replacing = false
            if (paste) onPaste() else photo?.let { recognise(it) }
        }) { Text(tr(R.string.replace_ok)) } },
        dismissButton = { TextButton(onClick = { replacing = false; onClose() }) { Text(tr(R.string.keep)) } })
}

@Composable
private fun CropFrame(bitmap: Bitmap, bounds: Rect, onChange: (Rect) -> Unit) {
    val tint = LocalAu.current.mark
    val latest by androidx.compose.runtime.rememberUpdatedState(bounds)
    BoxWithConstraints(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        val ratio = bitmap.width.toFloat() / bitmap.height
        val w = minOf(maxWidth, maxHeight * ratio)
        Box(Modifier.width(w).height(w / ratio)) {
            Image(bitmap.asImageBitmap(), tr(R.string.crop), modifier = Modifier.fillMaxSize())
            Canvas(Modifier.fillMaxSize().pointerInput(bitmap) {
                var left = false
                var top = false
                detectDragGestures(onDragStart = { pos ->
                    left = pos.x < latest.center.x * size.width
                    top = pos.y < latest.center.y * size.height
                }) { change, _ ->
                    val r = latest
                    val x = change.position.x / size.width
                    val y = change.position.y / size.height
                    onChange(Rect(if (left) x.coerceIn(0f, r.right - .08f) else r.left,
                        if (top) y.coerceIn(0f, r.bottom - .08f) else r.top,
                        if (!left) x.coerceIn(r.left + .08f, 1f) else r.right,
                        if (!top) y.coerceIn(r.top + .08f, 1f) else r.bottom))
                    change.consume()
                }
            }) {
                val r = Rect(bounds.left * size.width, bounds.top * size.height, bounds.right * size.width, bounds.bottom * size.height)
                val shade = Color.Black.copy(alpha = 0.62f)
                drawRect(shade, size = androidx.compose.ui.geometry.Size(size.width, r.top))
                drawRect(shade, Offset(0f, r.bottom), androidx.compose.ui.geometry.Size(size.width, size.height - r.bottom))
                drawRect(shade, Offset(0f, r.top), androidx.compose.ui.geometry.Size(r.left, r.height))
                drawRect(shade, r.topRight, androidx.compose.ui.geometry.Size(size.width - r.right, r.height))
                drawRect(tint, r.topLeft, r.size, style = Stroke(2.dp.toPx()))
                listOf(r.topLeft, r.topRight, r.bottomLeft, r.bottomRight).forEach { drawCircle(tint, 7.dp.toPx(), it) }
            }
        }
    }
}

@Composable
private fun CameraPreview(capture: ImageCapture, onError: () -> Unit) {
    val ctx = LocalContext.current
    val owner = LocalLifecycleOwner.current
    val view = remember { PreviewView(ctx).apply { scaleType = PreviewView.ScaleType.FILL_CENTER } }
    DisposableEffect(owner, capture) {
        var disposed = false
        var bound: ProcessCameraProvider? = null
        val preview = Preview.Builder().build().also { it.setSurfaceProvider(view.surfaceProvider) }
        try {
            val future = ProcessCameraProvider.getInstance(ctx)
            future.addListener({
                if (!disposed) {
                    try {
                        val provider = future.get()
                        provider.bindToLifecycle(owner, CameraSelector.DEFAULT_BACK_CAMERA, preview, capture)
                        bound = provider
                    } catch (_: Exception) { onError() }
                }
            }, ContextCompat.getMainExecutor(ctx))
        } catch (_: Exception) { onError() }
        onDispose {
            disposed = true
            bound?.unbind(preview, capture)
        }
    }
    AndroidView({ view }, Modifier.fillMaxSize())
}
