# Seeed XIAO ESP32-S3 SRR-1 qualification firmware

Target hardware is the documented Seeed Studio XIAO ESP32-S3 B2B controller paired with the Wio-SX1262 B2B kit. ESP-IDF target is esp32s3. This qualification image tests the RP13E/SRR-1 codec and the ESP-IDF mbedTLS SHA-256 provider against the standard SHA-256("abc") known-answer vector. It does not initialize the SX1262 radio, configure GPIO38, install manifests, access actuators, enable network updates, or provision trust keys. A partition-backed storage adapter is compiled but explicitly disabled by default through Kconfig; the firmware asserts that the storage callbacks remain unavailable.

## Build and flash

Use Espressif ESP-IDF 5.3 or compatible 5.x:

```sh
cd esp32/srr1_qualification
idf.py set-target esp32s3
idf.py build
idf.py -p PORT flash monitor
```

The custom partition table reserves two 64 KiB data slots; this firmware does not write them. Before flashing, verify exact board revision, flash capacity, bootloader configuration and existing partition layout. Do not overwrite the working RP-13 image or stored data.

## Boot measurements

The firmware reports fixed-vector codec correctness, average decode time over 100,000 iterations, free and minimum heap, and FreeRTOS stack high-water mark. Record chip/module revision, IDF version, CPU frequency, flash size, compiler settings and serial log with the measurements.

## Scope and current storage status

The portable C persistence engine now uses an explicit 113-byte big-endian slot header, incremental hash-provider callbacks, fixed 256-byte read/write chunks, CRC and digest read-back validation, and an inactive-slot aligned four-byte commit word written last. Host C99 tests exercise durable-flash simulation, sequence anti-replay, corruption, signature rejection and reboot at each modeled storage operation.

This does not yet constitute production ESP32 persistence. The ESP-IDF-specific flash adapter and vetted cryptographic provider are not wired into this image. Do not enable manifest installation until those adapters are reviewed and tested on hardware. No radio, OTA, signer trust, network update, or actuator execution is enabled.
