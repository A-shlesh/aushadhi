package app.aushadhi.data

import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import java.security.MessageDigest

/** The final model files the app accepts (PLAN.md section 6): same weights, original or split-tensor GGUF. */
data class KnownModel(val label: String, val size: Long, val sha256: String)

object ModelStore {
    val KNOWN = listOf(
        KnownModel("aushadhi-r1-qwen2pre-split-Q4_K_M.gguf", 2_741_244_416L,
            "cf0ce8bbfc250263008bc299edbae3d9e32503f0bfc262be243cba72be06ace0"),
        KnownModel("aushadhi-r1-qwen2pre-Q4_K_M.gguf", 2_741_241_664L,
            "86eca3fb73ba5f24bffa27422927444ab484234067fee8dfebec102facb5cac4"),
    )

    private const val PREFS = "model"

    fun savedUri(context: Context): Uri? =
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString("uri", null)?.let(Uri::parse)
            ?.takeIf { uri -> context.contentResolver.persistedUriPermissions.any { it.uri == uri && it.isReadPermission } }

    fun save(context: Context, uri: Uri, model: KnownModel) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .putString("uri", uri.toString()).putString("label", model.label).apply()
    }

    fun forget(context: Context) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().clear().apply()
    }

    fun size(context: Context, uri: Uri): Long =
        context.contentResolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)?.use { c ->
            if (c.moveToFirst()) c.getLong(0) else -1L
        } ?: -1L

    fun bySize(size: Long): KnownModel? = KNOWN.firstOrNull { it.size == size }

    /** sha256 of the whole file, reporting progress 0..1. ~2.7 GB: takes several seconds on a phone. */
    fun sha256(context: Context, uri: Uri, total: Long, progress: (Float) -> Unit): String {
        val md = MessageDigest.getInstance("SHA-256")
        val buf = ByteArray(4 shl 20)
        var done = 0L
        val stream = context.contentResolver.openInputStream(uri) ?: error("File unavailable")
        stream.use { input ->
            while (true) {
                val n = input.read(buf)
                if (n < 0) break
                md.update(buf, 0, n)
                done += n
                progress(if (total > 0) done.toFloat() / total else 0f)
            }
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }
}
