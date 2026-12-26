plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
android {
    namespace = "io.github.safayatibrahim.leanclip"
    compileSdk = 35
    defaultConfig {
        applicationId = "io.github.safayatibrahim.leanclip"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
    }
}
