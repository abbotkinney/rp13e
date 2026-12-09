# RP-13E

RP-13E protocol profile and implementation workbench.

## Current repository status

This repository currently contains draft profile documents, registry data,
and example vectors. The table builder below is an executable Python demo.
It is **not** a complete protocol implementation, and cross-runtime
conformance has not yet been demonstrated.

#
 
## Android-facing RP-13E index dashboard

A responsive, read-only browser dashboard and local Meshtastic host bridge are available in `rp13e_dashboard.py` and `web/index.html`. It exposes status, node discovery, packet activity, and RPRL/RPFS schema panels. See [the Android-facing setup guide](docs/ANDROID-INDEX-AND-BRIDGE.md). This is a browser dashboard, not a native Android APK; the radio must be accessible to the host process. Packet transmission and radio configuration are disabled in the dashboard API.

## Meshtastic host transport adapter (experimental)

A host-side adapter carries the experimental 19-byte x256 envelope as a Meshtastic `PRIVATE_APP` binary packet. It uses the Meshtastic Python Client API and does not replace firmware or modify radio configuration. See [the adapter guide](docs/MESHTASTIC-RP13E-ADAPTER.md), implementation `meshtastic_rp13e_bridge.py`, and offline tests `tests/test_meshtastic_rp13e_bridge.py`.

This is not a live radio test or ESP32 firmware integration. The adapter currently uses the x256 reference profile's keyed BLAKE2s-24 tag; SipHash-2-4 remains a separate reference primitive and is not negotiated here. Replay state remains in-memory and must become durable/atomic before production use.

# Experimental x256 reference runtime

`rp13e_x256.py` implements a Python reference decoder for the experimental 19-octet RF envelope: header validation, peer/context admission, BLAKE2s-24 authentication, constant-time tag comparison, monotonic replay rejection, and legacy-frame downgrade rejection for peers marked `require_rp13e`. Run its golden-vector runtime tests with:

```sh
python -m unittest discover -s tests -p 'test_x256_runtime.py' -v
```

This is a research/reference implementation only. It does not establish C99, JavaScript, ESP32, persistent replay-state, atomic application-commit, production key-storage, or deployment conformance. The 24-bit tag remains limited to the experimental LoRa/Audio-FSK profile. See [the x256 density investigation](docs/X64-X256-DENSITY-INVESTIGATION.md).

## Smart-node relay and sparse-fax profile

[SMART_NODE_RELAY_AND_SPARSE_FAX_PROFILE.md](docs/SMART_NODE_RELAY_AND_SPARSE_FAX_PROFILE.md) records the current capability boundary and proposed relay/cache authorization, TTL and backpressure, Oscar telemetry, sparse-fax recovery, and airtime/energy accounting rules. A focused regression test checks that malformed headers and disallowed contexts are rejected before MAC computation:

```sh
python -m unittest discover -s tests -p 'test_smart_node_profile_contract.py' -v
```

The profile is not a wire-format amendment and does not claim that the proposed relay, cache, fax-recovery, or radio-accounting subsystems are implemented.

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
