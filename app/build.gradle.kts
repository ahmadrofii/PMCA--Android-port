plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

android {
    namespace = "com.bro.pmca"
    compileSdk = 34
    defaultConfig {
        applicationId = "com.bro.pmca"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "0.1"
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

chaquopy {
    defaultConfig {
        version = "3.11"
        pip {
            install("asn1crypto")
            install("axmlparserpy==0.0.4")
            install("certifi")
            install("pycryptodomex")
            install("pyyaml")
            install("tlslite-ng")
        }
    }
}
