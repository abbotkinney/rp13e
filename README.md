# RP-13E

RP-13E protocol profile and implementation workbench.

## Current repository status

The R-LINK transport-independent foundation and standalone LoRa Room are now
merged into `main` (PR #13). They provide an initial software-side transport,
routing, gateway, telemetry, and dashboard foundation.

**This does not mean the RP-13E wire protocol runtime is complete.** The
repository still lacks the complete normative RP-13E v2 specification,
production authentication/replay/peer-policy runtime, cross-runtime
conformance, and a verified ESP32 firmware build. See
[docs/RECOVERY-AND-IMPLEMENTATION-GAPS.md](docs/RECOVERY-AND-IMPLEMENTATION-GAPS.md)
for the current implementation boundary and recovery inventory.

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
byte layouts, corrected hex, CRC, and limitations. These are demonstration
fixtures, not proof of RP-13E receiver conformance.

## Planned RP-13E protocol implementation work

The following remain pending until their source and tests are committed:
- Normative RP-13 v1 and RP-13E v2 specifications with a clear authority hierarchy.
- Python, browser JavaScript, C99 host, and ESP32 runtime implementations.
- Normative binary RPEX layout and deterministic RPAT/RPEX bundle generation.
- Registry binding generator and normative bundle packer.
- Cross-runtime golden vectors and automated conformance tests.
- RP-13E authenticated envelope, peer policy, replay protection, anti-downgrade,
  key lifecycle, and revocation integrated into the actual receiver path.
- ESP-IDF application entry point and verified PlatformIO builds.

Do not interpret planned paths or target configurations as implemented code.
See [docs/INTEROPERABILITY.md](docs/INTEROPERABILITY.md) for the protocol
conformance target and
[docs/SECURITY-PEER-TABLE-AND-CI.md](docs/SECURITY-PEER-TABLE-AND-CI.md)
for the security-runtime implementation contract.
