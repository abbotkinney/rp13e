# Venice Mesh Android Companion 0.1.0

USB-host discovery app for the Seeed XIAO ESP32-S3 + Wio-SX1262 kit.

## Current functionality
- Detects USB devices attached through USB-C OTG.
- Displays USB vendor/product IDs and interface counts.
- Requests Android USB permission only after the user taps the device button.
- Does not configure, transmit through, erase, or flash the radio.

## Current limitation
This is the first Android integration milestone, not yet the full Meshtastic client. It does not open the serial interface or decode Meshtastic protobuf packets, so it cannot yet show live mesh nodes. The next milestone adds a tested USB-serial transport and Meshtastic packet decoder. Do not treat USB enumeration as proof of radio communication.

## Build
Requires JDK 17 and Android SDK Platform 35. CI builds a debug APK and publishes it as a workflow artifact.
