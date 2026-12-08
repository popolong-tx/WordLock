import java.util.Properties

plugins {
    id("com.android.application")
}

// 发布仓库不包含签名材料。存在 .signing/ 时使用正式签名，否则回退到 Android debug 签名。
val signingFile = rootProject.file(".signing/signing.properties")
val keystoreFile = rootProject.file(".signing/standalone.p12")
val hasReleaseSigning = signingFile.exists() && keystoreFile.exists()
val signing = Properties().apply {
    if (signingFile.exists()) signingFile.inputStream().use { load(it) }
}

android {
    namespace = "com.wordlock.app"
    compileSdk { version = release(37) }

    defaultConfig {
        applicationId = "com.wordlock.app"
        minSdk = 23
        targetSdk = 37
        versionCode = 3
        versionName = "1.1-harmonyos"
    }

    signingConfigs {
        if (hasReleaseSigning) {
            create("standalone") {
                storeFile = keystoreFile
                storePassword = signing.getProperty("storePassword")
                keyAlias = "standalone"
                keyPassword = signing.getProperty("storePassword")
            }
        }
    }

    buildTypes {
        debug {
            if (hasReleaseSigning) signingConfig = signingConfigs.getByName("standalone")
        }
        release {
            signingConfig = signingConfigs.getByName(if (hasReleaseSigning) "standalone" else "debug")
            optimization { enable = false }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }

    lint {
        abortOnError = false
        checkReleaseBuilds = false
    }
}
