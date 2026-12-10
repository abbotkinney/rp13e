# ESP32 SRR-1 qualification firmware

This is a non-destructive codec qualification target. It does not install manifests, access actuators, enable network updates, or provision trust keys.

## Build and flash

Install Espressif ESP-IDF 5.3 or a compatible 5.x release, activate its environment, then:

```sh
cd esp32/srr1_qualification
idf.py set-target esp32
idf.py build
idf.py -p PORT flash monitor
```

The default partition table reserves two 64 KiB data slots for a future storage adapter. The current firmware does not write either slot. Do not flash to a board until its exact module, flash size, bootloader configuration and partition layout are confirmed.

## Measurements emitted at boot

| Metric | Method | Interpretation |
|---|---|---|
| Codec correctness | fixed golden vector | pass/fail |
| Decode average | 100,000 iterations, esp_timer | target-specific average, not p95 |
| Free heap | heap_caps_get_free_size | free 8-bit-capable heap |
| Minimum heap | heap_caps_get_minimum_free_size | low-water mark since boot |
| Stack high-water | uxTaskGetStackHighWaterMark | remaining task stack in words |

Record chip model/revision, IDF version, CPU frequency, flash size, compiler optimization, board/module and serial log alongside results.

## Deliberate scope limit

The portable C manifest verifier currently stages up to 64 KiB in static RAM. That is not acceptable as an assumed ESP32 memory budget. The next storage-engine change must introduce incremental SHA-256 callbacks and bounded streaming verification before enabling manifest installation. The current target intentionally compiles and measures only the 8-byte codec. No flash write, OTA, signer trust or real-world node execution is enabled.
