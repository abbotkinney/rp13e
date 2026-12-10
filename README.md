# RP-13E

RP-13E protocol profile and implementation workbench.

## Current repository status

This repository currently contains draft profile documents, registry data,
and example vectors. The table builder below is an executable Python demo.
It is **not** a complete protocol implementation, and cross-runtime
conformance has not yet been demonstrated.

## Table demo

Requires Python 3.10+ and no third-party packages:

```sh
python3 tools/show_tables.py
```

This generates demo fixtures in `generated/`:
- `anchors.bin` — packed WGS84 E7 anchor coordinates.
- `atoms.bin` and `atoms.index.json` — UTF-8 atom payload and index.
- `tables.bin` — provisional JSON-encoded expansion-rule fixture.\n- `manifest.json` — row metadata and SHA-256 digests for generated demo files.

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


## Optional browser acceleration

See [`docs/WEBGPU-CONFORMANCE.md`](docs/WEBGPU-CONFORMANCE.md) for the optional WebGPU table/runtime adapter contract, CPU-oracle requirements, and trust boundaries. WebGPU is not required by embedded runtimes and does not change registry or wire formats.
