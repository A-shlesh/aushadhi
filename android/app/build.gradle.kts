plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.jetbrains.kotlin.android)
    alias(libs.plugins.compose.compiler)
}

// prompts/system.txt is frozen: copy it into the APK at build time so the app always uses the exact file.
val speechDir = rootProject.file("../tools/speech")
val speechAssets = listOf(
    "swanada-swanada_kn_ctc_int8.onnx",
    "swanada-preprocessor.onnx",
    "swanada-kn_vocab.json",
    "ninada-kn.onnx",
    "ninada-vocabs.json",
    "swanada-LICENSE",
    "ninada-LICENSE",
    "ort-LICENSE",
    "ort-notices.txt",
)
val copyPromptAsset by tasks.registering(Sync::class) {
    from(rootProject.file("../prompts/system.txt"))
    from(rootProject.file("../app/prepared.json"))
    from(speechDir) { include(speechAssets); into("speech") }
    from(rootProject.file("OFFLINE_SPEECH.md")) { into("speech") }
    doFirst {
        check((speechAssets + "onnxruntime-android.aar").all { speechDir.resolve(it).isFile }) {
            "Run python scripts/setup_speech.py from the repository root first."
        }
    }
    into(layout.buildDirectory.dir("generated/promptAssets"))
}

android {
    namespace = "app.aushadhi"
    compileSdk = 36

    defaultConfig {
        applicationId = "in.aushadhi.app"
        minSdk = 33
        // Match the native engine. Camera and OCR also ship libraries for unsupported ABIs.
        ndk { abiFilters += "arm64-v8a" }
        targetSdk = 36
        testInstrumentationRunner = "app.aushadhi.SpeechProbe"
        versionCode = 1
        versionName = "1.0"
    }

    // Keep all supported interface languages available offline, including in bundles.
    bundle { language { enableSplit = false } }
    sourceSets["main"].assets.srcDir(layout.buildDirectory.dir("generated/promptAssets"))

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            // hackathon build: signed with the local debug key
            signingConfig = signingConfigs.getByName("debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    packaging { jniLibs.useLegacyPackaging = true } // Native backend discovery requires extracted libraries.
    buildFeatures { compose = true; buildConfig = true }
    // MediaPlayer opens narration using AssetManager.openFd, which requires uncompressed assets.
    androidResources { noCompress += listOf("json", "mp3", "onnx") }
}

tasks.named("preBuild") { dependsOn(copyPromptAsset) }

kotlin {
    compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) }
}

dependencies {
    implementation(files(speechDir.resolve("onnxruntime-android.aar")))
    implementation(project(":lib"))
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.kotlinx.coroutines.android)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.compose.material.icons.extended)
    implementation(libs.compose.ui.tooling.preview)
    debugImplementation(libs.compose.ui.tooling)

    implementation(libs.mlkit.text.recognition)
    implementation(libs.camera.camera2)
    implementation(libs.camera.lifecycle)
    implementation(libs.camera.view)

    testImplementation(libs.junit)
    testImplementation(libs.orgjson)
}
