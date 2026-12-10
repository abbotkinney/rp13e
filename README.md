# RP-13E

RP-13E protocol profile and implementation workbench.

## Current repository status

This repository contains draft RP-13/RP-13E profile documents, registry data,
reference implementations, example vectors and experimental runtime work.
It is **not** a complete normative protocol implementation. The SRR-1 research
branch has its own multi-language golden-vector and two-machine conformance
tests; those results do not imply full RP-13E or production network conformance.

## SRR-1 smart registry runtime (research branch)

Branch: `experiment/srr-1-memory-runtime` · Draft PR: [#6](https://github.com/abbotkinney/rp13e/pull/6)

The branch contains a Python semantic registry runtime, JavaScript runtime,
portable C99 codec and bounded streaming dual-slot manifest persistence.
C99 tests model durable flash, aligned writes, corruption, anti-replay and
reboots across storage-operation failure points. The ESP32-S3 qualification
firmware targets the documented Seeed XIAO ESP32-S3 B2B + Wio-SX1262 kit,
it exercises the codec, ESP-IDF mbedTLS SHA-256 and a pinned MIT-licensed ESPHome port of libsodium for Ed25519 verification; it does not touch the radio or GPIO38. The partition-backed flash adapter is compiled but disabled by default, and the firmware asserts that it remains disabled.

See [SRR-1 semantic bundle and transport](docs/SRR-1-SEMANTIC-TRANSPORT.md),
[SRR-1 two-node registry session](docs/SRR-1-TWO-NODE-REGISTRY.md),
[SRR-1 bounded persistence](docs/SRR-1-BOUNDED-STREAMING-PERSISTENCE.md),
[hardware qualification plan](docs/SRR-1-HARDWARE-QUALIFICATION-PLAN.md),
[trust-anchor and anti-rollback plan](docs/SRR-1-ESP32-TRUST-ANCHOR-AND-ANTI-ROLLBACK.md),
and [signed dictionary update](docs/SRR-1-SIGNED-DICTIONARY-UPDATE.md).
The C99 branch now includes the bounded SRB1 semantic bundle parser, triple lookup indexes, node boot-time semantic loading, typed hello/chunk transport framing, and an offset-checked streaming receiver wired to an inactive-slot flash installer. The strict C99 suites (including end-to-end transport-to-flash install), Python and JavaScript conformance, RP13E SRR-1 and two-machine workflows passed on the current branch head. The ESP-IDF compile for the latest integrated modules is still running; no physical board test or live transport test is claimed. The ESP-IDF project now uses the official installer action with ESP-IDF v5.3.6, tests SHA-256 and Ed25519 against known-answer vectors, and compiles the gated partition adapter; the final build is pending. No physical board test, production trust-anchor provisioning, manifest installation, OTA or actuator authority is claimed.

#

## CHIRP capability leases (experimental)

The authenticated SRR-1 peer-session branch now includes the first CHIRP (Chirp Handshake, Identity, Rights & Permissions) C99 lease engine. CHIRP layers proof-tested, policy-issued, expiring capabilities over an authenticated session; HELLO remains discovery and grants no authority. Reverse-pointer references to known authenticated descriptors are called **chirpbacks**. See [CHIRP design, security boundaries, and decision/action record](docs/CHIRP-CAPABILITY-LEASES.md). The current milestone implements the local lease engine and test hooks; canonical wire encoding, remote grant exchange, adapter enforcement, and chirpback conformance remain pending.


## RP13E federation architecture proposal

The current design research expands CHIRP beyond session authentication into discovery, handshake, node/device/point/content identity, rights, action permissions, contribution evidence, and post-action ledger decisions. It also catalogs reverse-pointer companions (callbacks, webhooks, reverse indexes, content-addressed references, cache validators, tombstones, reverse-path routing, and store-carry-forward), proposes a reciprocal peer-history graph, multi-path/contact-aware routing, adapter capability profiles and packet classes, and non-monetary service credits with optional federation credentials. This is a **design proposal**, not an implementation claim. See [the full architecture and research/action record](docs/RP13E-CHIRP-REVERSE-PEER-ROUTING-ECONOMY.md).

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
- Normative Python/JavaScript/C99/ESP32 protocol runtimes beyond the experimental SRR-1 subset.
- Registry binding generator and normative bundle packer.
- Full-protocol cross-runtime golden vectors and automated conformance beyond SRR-1.
- Production trust-anchor provisioning/rotation, physical flash and power-failure qualification, and verified production flashing.

Do not interpret planned paths or target configurations as implemented code.
See [docs/INTEROPERABILITY.md](docs/INTEROPERABILITY.md) for current status.

## Experimental density branch

The isolated [x256 density investigation](docs/X64-X256-DENSITY-INVESTIGATION.md) records the proposed authenticated x256 inner payload, its dependency on a fully specified 19-byte envelope and MAC transcript, and the verification gates. It does not claim x256 is implemented or interoperable.
