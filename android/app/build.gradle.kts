plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.panda.laundromart"
    compileSdk = 34
    defaultConfig {
        applicationId = "com.panda.laundromart"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
        // Emulator -> host machine. Change for a real server (use https://).
        buildConfigField("String", "API_BASE_URL", "\"http://10.0.2.2:8069/panda/api/\"")
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            buildConfigField("String", "API_BASE_URL", "\"https://YOUR-ODOO-DOMAIN/panda/api/\"")
        }
    }
    buildFeatures { compose = true; buildConfig = true }
    composeOptions { kotlinCompilerExtensionVersion = "1.5.14" }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.06.00")
    implementation(composeBom)
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.0")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.3")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.3")
    implementation(platform("com.google.firebase:firebase-bom:33.1.2"))
    implementation("com.google.firebase:firebase-messaging")
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-gson:2.11.0")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")
    debugImplementation("androidx.compose.ui:ui-tooling")
}

// Push notifications are enabled only when you add app/google-services.json (see README).
if (file("google-services.json").exists()) {
    apply(plugin = "com.google.gms.google-services")
}
