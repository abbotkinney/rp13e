# Android companion for Seeed Wio-SX1262 kit

Target hardware: Seeed Studio XIAO ESP32-S3 with Wio-SX1262 radio module, connected to Android over USB-C OTG. The app requests Android USB-host permission explicitly and leaves existing Meshtastic firmware intact.

## Milestone A — USB discovery
Lists attached USB devices, vendor/product IDs, interface count, and permission state. Android permission is requested only after a user taps the corresponding button.

## Not yet implemented
- USB serial driver selection and opening the serial endpoint.
- Meshtastic serial framing and protobuf decoding.
- Live node/event display from the radio.
- RP13E envelope verification in Android.
- Durable replay-state storage and key provisioning UI.

These are separate gates. The app must not claim live mesh connectivity until serial and protobuf paths pass fixture tests and then a short user-approved hardware session.

## Build and install
GitHub Actions builds a debug APK. Open the workflow run, scroll to Artifacts, and download the artifact named venice-mesh-android-debug. Android may require approval to install an APK downloaded outside Play Store. No phone-connected hardware test is performed by CI.
