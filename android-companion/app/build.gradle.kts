plugins {
 id("com.android.application")
 id("org.jetbrains.kotlin.android")
}
android {
 compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
 kotlinOptions { jvmTarget = "17" }
 namespace = "org.venicemesh.rp13e"
 compileSdk = 35
 dependencies {
  implementation("com.github.mik3y:usb-serial-for-android:3.8.1")
  implementation("org.meshtastic:protobufs:2.7.23")
 }
 defaultConfig {
  applicationId = "org.venicemesh.rp13e"
  minSdk = 26
  targetSdk = 35
  versionCode = 1
  versionName = "0.1.0"
 }
}
