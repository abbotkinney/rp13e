# SRR-1 hardware qualification plan

## Test gates

| Gate | Procedure | Pass condition | Current status |
|---|---|---|---|
| H0 | ESP-IDF compile | clean build for selected target | CI queued/pending |
| H1 | Codec golden vector | exact 8 bytes and successful decode | firmware self-test added |
| H2 | Heap | record free/minimum heap before and after loop | firmware telemetry added |
| H3 | Stack | record FreeRTOS high-water mark | firmware telemetry added |
| H4 | Timing | 100k decode iterations, average time recorded | firmware telemetry added |
| H5 | Persistence | incremental hash + flash adapter + readback | blocked on streaming crypto/storage implementation |
| H6 | Power interruption | cut power at every write/flush/commit boundary; old or new valid slot must boot | not run |
| H7 | Security | provisioned key, signature verification, anti-rollback state | not run |
| H8 | Long-run | repeated updates, wear accounting, brownout and reboot loops | not run |

## Required test record

| Field | Required value |
|---|---|
| Board/module | exact manufacturer and module |
| Chip | ESP32 variant, revision |
| Flash | size, mode, partition table |
| Firmware | commit SHA, ESP-IDF version |
| Build | compiler version, optimization, sdkconfig hash |
| Runtime | CPU frequency, heap free/minimum, stack high-water |
| Benchmark | iterations, total duration, average decode time |
| Recovery | interruption point, boot slot, digest and sequence |
| Security | public-key fingerprint, verifier version, anti-rollback mechanism |

## Safety

No production keys, OTA credentials, network update service or actuator handlers belong in this test image. Do not run flash tests on a user's board until exact board and flash layout are confirmed. Never interpret a CI compile as physical hardware validation.
