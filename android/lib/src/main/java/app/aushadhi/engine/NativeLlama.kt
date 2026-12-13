package app.aushadhi.engine

/** JNI bindings to aushadhi_engine.cpp. Call only from [LlamaEngine]'s single thread. */
internal object NativeLlama {
    init {
        System.loadLibrary("aushadhi-engine")
    }

    external fun init(nativeLibDir: String)
    external fun load(fd: Int, nCtx: Int, nThreads: Int): Int
    external fun cachePrefix(prefix: String): Int
    external fun start(prompt: String, maxTokens: Int, useCache: Boolean): Int
    external fun reusedTokens(): Int
    external fun next(): String?
    external fun finishReason(): Int
    external fun generatedTokens(): Int
    external fun unload()
    external fun systemInfo(): String
}
