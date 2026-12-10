# SRR-1 hardware qualification plan

| Gate | Procedure | Pass condition | Current status |
|---|---|---|---|
| H0 | ESP-IDF compile for ESP32-S3 | clean CI build on pinned ESP-IDF v5.3.6 | compile passed for commit 83dbe25; adapter hardening commit 7049711 queued for CI |
| H1 | Codec golden vector | exact 8 bytes and successful decode | implemented; previous ESP32-S3 compile passed |
| H2 | Heap | record free/minimum heap before and after loop | telemetry implemented; physical run pending |
| H3 | Stack | record FreeRTOS high-water mark | telemetry implemented; physical run pending |
| H4 | Timing | 100k decode iterations | telemetry implemented; physical run pending |
| H5 | Portable persistence | streaming hash, bounded 256-byte chunks, canonical header, dual slots | host C99 tests pass |
| H6 | Failure/reboot simulation | durable flash model reset at every storage operation | host test pass; real power-cut test pending |
| H7 | ESP32 crypto/storage adapters | SHA-256 and Ed25519 known-answer tests; reviewed partition adapter | CI compile passed before fail-closed partition-flag hardening; storage gated off |
| H8 | Trust anchor | authenticate and provision public key; test rotation and anti-rollback | not implemented; no production key installed |
| H9 | Long-run | repeated updates, wear accounting, brownout and reboot loops | not run |\n| S1 | Two-node registry session | hello negotiation, authenticated manifest acceptance and bounded export API | C99 API + negotiation tests added; transport and semantic payload decoding pending |

See [ESP32-S3 trust-anchor and anti-rollback plan](SRR-1-ESP32-TRUST-ANCHOR-AND-ANTI-ROLLBACK.md) before enabling any manifest installation or irreversible security setting.

## Required hardware record

Record exact board/module, chip variant and revision, flash size/mode/partition table, firmware commit, ESP-IDF and compiler versions, optimization and sdkconfig hash, CPU frequency, heap/stack measurements, benchmark duration, serial log, interruption point, boot slot, digest/sequence and verifier/key fingerprints.

## Safety

The qualification image does not initialize the SX1262 or GPIO38, write manifest slots, perform OTA, provision production keys, or execute actuator handlers. The partition adapter is compiled but disabled by default and the firmware asserts that it remains disabled. No physical flash or power-interruption test has been performed. Never interpret a CI compile as physical hardware validation. Confirm exact board revision and flash layout before any flash operation.
