// Aushadhi on-device engine: a small JNI layer over llama.cpp (b12843), based on the official
// examples/llama.android ai_chat.cpp. Differences from the example:
//  * single-turn requests only (no chat history, no context shifting): every request is
//    "<|im_start|>user\n" + rules + "\n\n" + medicine message + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n",
//    built in Kotlin exactly as in training and eval (docs/MERGE_GGUF.md);
//  * prefix-state cache: the fixed rules prefix is decoded once after loading, its sequence state
//    (attention KV + recurrent state; Qwen3.5 is hybrid) is saved with llama_state_seq_get_data and
//    restored before each request, so only the medicine part is read;
//  * sampling as in configs/aushadhi-r1-qwen2pre.json and llama-server: a fresh sampler per request
//    (seed 42), primed with the prompt tokens like server-context.cpp init_sampler();
//  * weights stay memory-mapped (use_extra_bufts = false): the repacked copy needs ~2.8 GB of extra RAM
//    and gets the app killed on an 8 GB phone.
#include <android/log.h>
#include <jni.h>
#include <string>
#include <vector>
#include <unistd.h>

#include "common.h"
#include "sampling.h"
#include "llama.h"
#include <cstdio>
#define LOG_TAG "aushadhi-engine"
#include "logging.h"

static FILE * g_model_file = nullptr;
static constexpr int BATCH_SIZE = 512;

static llama_model   *g_model   = nullptr;
static llama_context *g_ctx     = nullptr;
static common_batch   g_batch;
static common_sampler *g_sampler = nullptr;
static int            g_n_ctx   = 4096;

// prefix-state cache
static std::vector<llama_token> g_prefix_tokens;
static std::vector<uint8_t>     g_prefix_state;

// current request
static llama_pos   g_pos       = 0;
static int         g_n_gen     = 0;
static int         g_max_gen   = 1024;
static std::string g_pending;   // bytes of an incomplete UTF-8 character
static int         g_reused    = 0;
// Keep the numeric mapping in sync with FinishReason.fromNative().
enum class Finish { Complete = 0, Limit = 1, DecodeError = 2 };
static Finish g_finish = Finish::DecodeError;

static common_params_sampling sampling_params() {
    common_params_sampling p;   // same defaults as llama-server; only the configured fields change
    p.temp           = 0.3f;
    p.top_p          = 0.9f;
    p.top_k          = 40;
    p.min_p          = 0.05f;
    p.penalty_repeat = 1.05f;
    p.seed           = 42;
    return p;
}

static int decode(const std::vector<llama_token> &toks, size_t from, llama_pos pos, bool last_logit) {
    for (size_t i = from; i < toks.size(); i += BATCH_SIZE) {
        const size_t n = std::min((size_t) BATCH_SIZE, toks.size() - i);
        g_batch.clear();
        for (size_t j = 0; j < n; j++) {
            const bool out = last_logit && (i + j == toks.size() - 1);
            g_batch.add(toks[i + j], pos + (llama_pos) (i + j - from), 0, out);
        }
        if (llama_process(g_ctx, LLAMA_PROCESS_TYPE_DECODE, g_batch.get()) != 0) {
            LOGe("decode failed at token %d", (int) i);
            return 1;
        }
    }
    return 0;
}

static std::string jstr(JNIEnv *env, jstring s) {
    const char *c = env->GetStringUTFChars(s, nullptr);
    std::string out(c);
    env->ReleaseStringUTFChars(s, c);
    return out;
}

// Java's NewStringUTF wants modified UTF-8; build the String from raw UTF-8 bytes instead
// (Kannada/Devanagari are fine either way, but emoji or 4-byte chars would break NewStringUTF).
static jstring utf8_to_jstring(JNIEnv *env, const std::string &s) {
    jbyteArray bytes = env->NewByteArray((jsize) s.size());
    env->SetByteArrayRegion(bytes, 0, (jsize) s.size(), (const jbyte *) s.data());
    jclass cls = env->FindClass("java/lang/String");
    jmethodID ctor = env->GetMethodID(cls, "<init>", "([BLjava/lang/String;)V");
    jstring enc = env->NewStringUTF("UTF-8");
    auto out = (jstring) env->NewObject(cls, ctor, bytes, enc);
    env->DeleteLocalRef(bytes);
    env->DeleteLocalRef(enc);
    env->DeleteLocalRef(cls);
    return out;
}

// length of the longest prefix of s that ends on a complete UTF-8 character
static size_t complete_utf8_len(const std::string &s) {
    size_t i = s.size();
    int back = 0;
    while (i > 0 && back < 4) {
        unsigned char c = (unsigned char) s[i - 1];
        if ((c & 0xC0) != 0x80) {   // lead byte or ASCII
            int need = (c & 0x80) == 0 ? 1 : (c & 0xE0) == 0xC0 ? 2 : (c & 0xF0) == 0xE0 ? 3 : 4;
            return (back + 1 >= need) ? s.size() : i - 1;
        }
        i--; back++;
    }
    return s.size();
}

extern "C" {

JNIEXPORT void JNICALL
Java_app_aushadhi_engine_NativeLlama_init(JNIEnv *env, jobject, jstring libDir) {
    llama_log_set(aichat_android_log_callback, nullptr);
    ggml_backend_load_all_from_path(jstr(env, libDir).c_str());
    llama_backend_init();
}

// path may be a /proc/self/fd/N path of a file picked with the Storage Access Framework
JNIEXPORT jint JNICALL
Java_app_aushadhi_engine_NativeLlama_load(JNIEnv *, jobject, jint fd, jint nCtx, jint nThreads) {
    // Load from the SAF file descriptor itself: Android refuses to reopen a Downloads file through
    // /proc/self/fd (no storage permission). The FILE* path still memory-maps the weights.
    const int own = dup(fd);
    if (own < 0) return 3;
    g_model_file = fdopen(own, "rb");
    if (!g_model_file) { close(own); return 3; }
    llama_model_params mp = llama_model_default_params();
    mp.use_extra_bufts = false;
    g_model = llama_model_load_from_file_ptr(g_model_file, mp);
    if (!g_model) { fclose(g_model_file); g_model_file = nullptr; return 1; }

    g_n_ctx = nCtx;
    llama_context_params cp = llama_context_default_params();
    cp.n_ctx = nCtx;
    cp.n_batch = BATCH_SIZE;
    cp.n_ubatch = BATCH_SIZE;
    cp.n_threads = nThreads;
    cp.n_threads_batch = nThreads;
    g_ctx = llama_init_from_model(g_model, cp);
    if (!g_ctx) { llama_model_free(g_model); g_model = nullptr; return 2; }
    g_batch = common_batch(g_ctx);
    LOGi("loaded: n_ctx %d, threads %d", nCtx, nThreads);
    return 0;
}

// Decode the fixed prefix once and keep its sequence state. Returns the prefix token count, or < 0.
JNIEXPORT jint JNICALL
Java_app_aushadhi_engine_NativeLlama_cachePrefix(JNIEnv *env, jobject, jstring jprefix) {
    g_prefix_tokens.clear();
    g_prefix_state.clear();
    llama_memory_clear(llama_get_memory(g_ctx), true);
    auto toks = common_tokenize(g_ctx, jstr(env, jprefix), true, true);
    if (decode(toks, 0, 0, false)) return -1;
    const size_t size = llama_state_seq_get_size(g_ctx, 0);
    g_prefix_state.resize(size);
    if (llama_state_seq_get_data(g_ctx, g_prefix_state.data(), size, 0) != size) {
        g_prefix_state.clear();
        return -2;
    }
    g_prefix_tokens = toks;
    LOGi("prefix cached: %d tokens, %zu bytes of state", (int) toks.size(), size);
    return (jint) toks.size();
}

// Start one request. Returns the prompt token count (> 0), or < 0 on error.
// useCache: restore the cached prefix state when the prompt starts with exactly the cached tokens.
JNIEXPORT jint JNICALL
Java_app_aushadhi_engine_NativeLlama_start(JNIEnv *env, jobject, jstring jprompt, jint maxTokens, jboolean useCache) {
    auto toks = common_tokenize(g_ctx, jstr(env, jprompt), true, true);
    if ((int) toks.size() + maxTokens > g_n_ctx) {
        LOGw("prompt %d + max %d tokens > n_ctx %d", (int) toks.size(), maxTokens, g_n_ctx);
        return -3; // reserve the full answer budget before decoding
    }
    size_t reuse = 0;
    const size_t np = g_prefix_tokens.size();
    if (useCache && np > 0 && toks.size() > np && std::equal(g_prefix_tokens.begin(), g_prefix_tokens.end(), toks.begin())) {
        llama_memory_clear(llama_get_memory(g_ctx), true);
        if (llama_state_seq_set_data(g_ctx, g_prefix_state.data(), g_prefix_state.size(), 0) > 0) reuse = np;
        else LOGw("prefix state restore failed, reading the whole prompt");
    } else if (useCache) {
        LOGw("prompt does not start with the cached prefix tokens, reading the whole prompt");
    }
    if (reuse == 0) llama_memory_clear(llama_get_memory(g_ctx), true);
    if (decode(toks, reuse, (llama_pos) reuse, true)) return -1;

    if (g_sampler) common_sampler_free(g_sampler);
    common_params_sampling sp = sampling_params();
    g_sampler = common_sampler_init(g_model, sp);
    for (auto t: toks) common_sampler_accept(g_sampler, t, false);

    g_pos = (llama_pos) toks.size();
    g_n_gen = 0;
    g_max_gen = maxTokens;
    g_pending.clear();
    g_reused = (int) reuse;
    g_finish = Finish::DecodeError;
    return (jint) toks.size();
}

JNIEXPORT jint JNICALL
Java_app_aushadhi_engine_NativeLlama_reusedTokens(JNIEnv *, jobject) { return g_reused; }

// Next piece of text: "" while a UTF-8 character is incomplete, null at the end (EOG or max tokens).
JNIEXPORT jstring JNICALL
Java_app_aushadhi_engine_NativeLlama_next(JNIEnv *env, jobject) {
    if (g_n_gen >= g_max_gen || g_pos >= g_n_ctx - 1) {
        g_finish = Finish::Limit;
        return nullptr;
    }
    const llama_token id = common_sampler_sample(g_sampler, g_ctx, -1);
    common_sampler_accept(g_sampler, id, true);
    if (llama_vocab_is_eog(llama_model_get_vocab(g_model), id)) {
        if (g_pending.empty()) g_finish = Finish::Complete;
        return nullptr;
    }

    g_batch.clear();
    g_batch.add(id, g_pos, 0, true);
    if (llama_process(g_ctx, LLAMA_PROCESS_TYPE_DECODE, g_batch.get()) != 0) return nullptr;
    g_pos++;
    g_n_gen++;

    g_pending += common_token_to_piece(g_ctx, id);
    const size_t n = complete_utf8_len(g_pending);
    std::string out = g_pending.substr(0, n);
    g_pending.erase(0, n);
    return utf8_to_jstring(env, out);
}

JNIEXPORT jint JNICALL
Java_app_aushadhi_engine_NativeLlama_finishReason(JNIEnv *, jobject) { return (int) g_finish; }

JNIEXPORT jint JNICALL
Java_app_aushadhi_engine_NativeLlama_generatedTokens(JNIEnv *, jobject) { return g_n_gen; }

JNIEXPORT void JNICALL
Java_app_aushadhi_engine_NativeLlama_unload(JNIEnv *, jobject) {
    if (g_sampler) { common_sampler_free(g_sampler); g_sampler = nullptr; }
    g_batch = common_batch();
    g_prefix_tokens.clear();
    g_prefix_state.clear();
    if (g_ctx) { llama_free(g_ctx); g_ctx = nullptr; }
    if (g_model) { llama_model_free(g_model); g_model = nullptr; }
    if (g_model_file) { fclose(g_model_file); g_model_file = nullptr; }
}

JNIEXPORT jstring JNICALL
Java_app_aushadhi_engine_NativeLlama_systemInfo(JNIEnv *env, jobject) {
    return env->NewStringUTF(llama_print_system_info());
}

} // extern "C"
