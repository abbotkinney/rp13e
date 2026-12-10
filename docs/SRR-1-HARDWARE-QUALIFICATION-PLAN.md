# SRR-1 hardware qualification plan

| Gate | Procedure | Pass condition | Current status |
|---|---|---|---|
| H0 | ESP-IDF compile for ESP32-S3 | clean CI build | passed on commit fe20e88a5656a258391d5cae48a87e2865eb87bf with aligned streaming storage; final firmware golden-byte assertion build pending |
| H1 | Codec golden vector | exact 8 bytes and successful decode | implemented in firmware and host tests |
| H2 | Heap | record free/minimum heap before and after loop | telemetry in firmware; physical run pending |
| H3 | Stack | record FreeRTOS high-water mark | telemetry in firmware; physical run pending |
| H4 | Timing | 100k decode iterations | telemetry in firmware; physical run pending |
| H5 | Portable persistence | streaming hash interface, bounded 256-byte chunks, canonical header, dual slots | host C99 tests pass |
| H6 | Failure/reboot simulation | durable flash model reset at every storage operation | host test pass; real power-cut test pending |
| H7 | ESP32 crypto/storage adapters | vetted SHA-256 and Ed25519 verification plus reviewed flash adapter | not implemented; installation must remain disabled |
| H8 | Security | provisioned key, anti-rollback state, trust-store controls | not run |
| H9 | Long-run | repeated updates, wear accounting, brownout and reboot loops | not run |

## Required hardware record

Record exact board/module, chip variant and revision, flash size/mode/partition table, firmware commit, ESP-IDF and compiler versions, optimization and sdkconfig hash, CPU frequency, heap/stack measurements, benchmark duration, serial log, interruption point, boot slot, digest/sequence and verifier/key fingerprints.

## Safety

The qualification image is codec-only. It does not initialize the SX1262 or GPIO38, write manifest slots, perform OTA, provision production keys, or execute actuator handlers. No physical flash or power-interruption test has been performed. Never interpret a CI compile as physical hardware validation. Confirm exact board revision and flash layout before any flash operation.
