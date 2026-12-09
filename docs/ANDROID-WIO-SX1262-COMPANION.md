# Android companion for Seeed Wio-SX1262 kit

Target hardware: Seeed Studio XIAO ESP32-S3 with Wio-SX1262 radio module, connected to Android over USB-C OTG. The app requests Android USB-host permission explicitly and leaves existing Meshtastic firmware intact.

## Milestone A — USB discovery

Lists attached USB devices, vendor/product IDs, interface count, and permission state. Android permission is requested only after a user taps the corresponding button.

## Milestone B — receive-only USB serial

The app uses usb-serial-for-android to probe supported CDC/CP210x/CH34x serial adapters, opens the first serial port at 115200 8-N-1, and reads bytes on a background thread. A streaming framer extracts Meshtastic serial API payload boundaries (0x94 0xC3 + 16-bit big-endian length). The screen displays frame count, payload size, and a short hex preview.

**Safety boundary:** this milestone sends no serial payloads, radio commands, configuration writes, firmware updates, or flash/erase operations. The serial library may initialize the host serial port; it does not intentionally transmit Meshtastic commands.

## Not yet implemented

- Meshtastic protobuf decoding and typed packet/node events.
- Live node table and normalized dashboard API adapter on Android.
- RP13E envelope verification in Android.
- Durable replay-state storage and key provisioning UI.
- Verified handling of every possible USB bridge/serial chipset and board-specific baud-rate behavior.

Do not claim live mesh connectivity based only on USB serial framing. Protobuf decoding and hardware validation remain separate gates.

## Hardware test procedure

1. Install the debug APK.
2. Close the Meshtastic app and Serial USB Terminal before opening this app, so only one app owns the USB interface.
3. Connect the Seeed kit using USB-C OTG. The phone cannot charge through the same port during this test; do this only when the phone has sufficient battery.
4. Tap **SCAN USB RADIO**, then **CONNECT** for the Seeed device and approve Android's USB permission prompt.
5. Check whether the screen reports serial connected and whether frame counters advance. The app is receive-only.
6. Tap **DISCONNECT** before handing the device back to another Android app.

If no frames appear, capture the USB VID/PID and app status text. Do not flash or reconfigure the board.

## Build and install

GitHub Actions builds a debug APK. Open the workflow run, scroll to Artifacts, and download the artifact named `venice-mesh-android-debug`. Android may require approval to install an APK downloaded outside Play Store. CI verifies compilation and packaging; it does not perform a phone-connected hardware test.
