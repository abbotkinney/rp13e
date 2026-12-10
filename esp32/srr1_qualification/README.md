# Seeed XIAO ESP32-S3 SRR-1 qualification firmware

Target hardware is the documented Seeed Studio XIAO ESP32-S3 B2B controller paired with the Wio-SX1262 B2B kit. ESP-IDF target is `esp32s3`; CI uses ESP-IDF v5.3.6.

## Qualification coverage

At boot the firmware runs:
- SRR-1 eight-byte codec golden-vector check.
- 100,000 decode iterations with average timing, free/minimum heap and FreeRTOS stack high-water telemetry.
- ESP-IDF mbedTLS SHA-256 known-answer test for the standard `abc` vector.
- libsodium Ed25519 verification known-answer test using RFC 8032 test vector 1.
- Fail-closed test proving Ed25519 verification rejects a signature when no trusted public key is installed.
- Assertion that manifest flash storage remains disabled by default.

The ESP-IDF crypto provider uses the pinned full `espressif/libsodium 1.0.22~1` component. Unlike the previous verification-only subset, this dependency includes the signing, key generation, X25519, BLAKE2b and AEAD primitives required by authenticated peer sessions. See [third-party notices](../../THIRD_PARTY_NOTICES.md). The test public key is a public RFC test vector and is cleared immediately after the test. It is not a production trust anchor.

## Build

```sh
cd esp32/srr1_qualification
idf.py set-target esp32s3
idf.py build
```

GitHub Actions installs ESP-IDF v5.3.6 with Espressif's installer action, then compiles this target.

## Storage safety

A partition-backed adapter for `srr_a` and `srr_b` is compiled. It checks partition bounds, four-byte write alignment and erase-sector alignment. Its Kconfig option `SRR1_ENABLE_MANIFEST_STORAGE` defaults to disabled; the qualification firmware asserts that initialization returns `ESP_ERR_NOT_SUPPORTED`. The adapter's flush is a no-op because ESP-IDF partition writes are synchronous; the portable core still performs complete read-back verification before writing the commit word.

No manifest installation is invoked. No production public key is provisioned or persisted. Do not enable the storage option until trust-anchor provisioning, anti-rollback state, physical flash layout, power-failure recovery and flash wear are qualified.

## Hardware safety

This image does not initialize the SX1262 radio, configure GPIO38, access actuators, enable OTA/network updates, or write either manifest partition. Before any future flash operation, verify exact board revision, flash capacity, bootloader configuration and existing partition layout. Do not overwrite the working RP-13 image or stored data.
