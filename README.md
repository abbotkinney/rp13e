# RP-13E

RP-13E protocol profile and implementation workbench.

## Current repository status

This repository currently contains draft profile documents, registry data,
and example vectors. The table builder below is an executable Python demo.
It is **not** a complete protocol implementation, and cross-runtime
conformance has not yet been demonstrated.

## Experimental x256 reference runtime

`rp13e_x256.py` implements a Python reference decoder for the experimental 19-octet RF envelope: header validation, peer/context admission, BLAKE2s-24 authentication, constant-time tag comparison, monotonic replay rejection, and legacy-frame downgrade rejection for peers marked `require_rp13e`. Run its golden-vector runtime tests with:

```sh
python -m unittest discover -s tests -p 'test_x256_runtime.py' -v
```

This is a research/reference implementation only. It does not establish C99, JavaScript, ESP32, persistent replay-state, atomic application-commit, production key-storage, or deployment conformance. The 24-bit tag remains limited to the experimental LoRa/Audio-FSK profile. See [the x256 density investigation](docs/X64-X256-DENSITY-INVESTIGATION.md).

## Table demo

Requires Python 3.10+ and no third-party packages:

```sh
python3 tools/show_tables.py
```

This generates demo fixtures in `generated/`:
- `anchors.bin` — packed WGS84 E7 anchor coordinates.
- `atoms.bin` and `atoms.index.json` — UTF-8 atom payload and index.
- `tables.bin` — provisional JSON-encoded expansion-rule fixture.

See [docs/TABLE-DEMO-FIXTURE-V1.md](docs/TABLE-DEMO-FIXTURE-V1.md) for
byte layouts, corrected hex, CRC, and limitations.

## Planned implementation work

The following remain pending until their source and tests are committed:
- Normative RP-13 v1 and RP-13E v2 specifications with a clear authority hierarchy.
- Python, browser JavaScript, C99 host, and ESP32 runtime implementations.
- Registry binding generator and normative bundle packer.
- Cross-runtime golden vectors and automated conformance tests.
- ESP-IDF application entry point and verified PlatformIO builds.

Do not interpret planned paths or target configurations as implemented code.
See [docs/INTEROPERABILITY.md](docs/INTEROPERABILITY.md) for current status.

## Experimental density branch

The isolated [x256 density investigation](docs/X64-X256-DENSITY-INVESTIGATION.md) records the proposed authenticated x256 inner payload, its dependency on a fully specified 19-byte envelope and MAC transcript, and the verification gates. It does not claim x256 is implemented or interoperable.
