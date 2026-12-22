# RP-13E recovery and implementation gaps

**Snapshot date:** 2026-12-16  
**Repository:** `abbotkinney/rp13e`  
**Recovery action:** R-LINK foundation PR #13 merged into `main` at
`2a3a5c1716d5e2a12488835e0db50b3b9114caea`.

This document distinguishes code present in `main` from work that remains
on draft pull requests or feature branches. A file existing on a branch is
not counted as integrated into the default branch.

## 1. What was restored

PR #13 restored the R-LINK foundation and standalone LoRa Room:

- Transport and packet-boundary C interfaces, with one channel-access
  authority per physical interface.
- Initial Rust routing, adapter ownership, compression/profile selection,
  and airtime-budgeting foundation.
- Transport, gateway, route, spectrum, and capability tables.
- Python gateway collector, SQLite store, outbox, gateway agent, and
  Reticulum/RNode adapter.
- Standalone LoRa Room dashboard and local Docker Compose deployment.

R-LINK is a transport-independent subsystem, not a second radio scheduler.
Its C headers are contracts, not complete drivers. The merged foundation
does not establish hardware readiness or full RP-13E protocol conformance.

## 2. RP-13E protocol runtime gaps

These are the main blockers to using RP-13E as a real interoperable protocol:

1. **Normative wire specification.** The complete RP-13E v2 frame/envelope
   rules, field ownership, versioning, exact lengths, endianness, error
   behavior, and authority hierarchy still need one normative specification.
   The current interoperability document is an acceptance target, not proof
   of implementation.

2. **Normative binary tables.** The demo `tables.bin` is JSON-encoded.
   The RPEX binary record layout, byte order, ordering, bounds, and CRC
   coverage are not yet frozen. RPAT/RPEX/anchor bundle generation and
   validation need deterministic implementations.

3. **Actual receiver/runtime.** The repository does not yet contain the
   complete Python, browser JavaScript, C99, and ESP32 receiver implementations
   needed to parse, authenticate, admit, expand, mutate state, and route
   frames consistently.

4. **Authentication integrated into receive.** The RP-13E envelope design
   and experimental code on branches are not the same as a production
   authenticated receive path. Key provisioning, peer lookup, key epochs,
   tag verification, constant-time comparison, and key rotation still need
   implementation and conformance evidence.

5. **Replay and anti-downgrade.** Durable or appropriately bounded replay
   state, counter rollover behavior, duplicate handling, and per-peer
   RP-13E-required downgrade rejection are not integrated into the main
   receiver path.

6. **Peer security table.** A production peer-security table design has not
   been established in the current main branch. The runtime table, collision
   handling, deletion/reinsertion behavior, secure key erasure, and associated
   tests remain unimplemented and require a separately reviewed design.

7. **Capability and admission enforcement.** Per-peer opcode, context,
   template, page, anycast, relay, and resource permissions need to be
   enforced at the receiver boundary. A policy document or registry alone
   does not enforce permissions.

8. **Cross-runtime conformance.** Shared byte-exact vectors must be consumed
   by Python, JavaScript, C99, and the ESP32 implementation. The current
   interoperability matrix records these categories as NOT RUN.

9. **Firmware build and hardware integration.** A complete ESP-IDF/PlatformIO
   application, board configuration, serial/radio integration, and verified
   firmware build are still missing. No physical radio test is claimed.

## 3. Work preserved outside main

These branches and draft PRs still contain valuable work. They should be
reviewed and integrated in dependency order, not merged as one large branch.

| Work | Preserved location | Current boundary |
|---|---|---|
| R-LINK envelope, admission, qualification | [PR #18](https://github.com/abbotkinney/rp13e/pull/18) | Draft; builds on PR #13. Envelope and admission work is not the production receiver. |
| R-LINK stabilization | [PR #14](https://github.com/abbotkinney/rp13e/pull/14) | Draft; additional adapter/gateway stabilization. |
| Universal gateways | [PR #16](https://github.com/abbotkinney/rp13e/pull/16) | Draft; based on stabilization. |
| HR, Oscar, RTile integration | [PR #19](https://github.com/abbotkinney/rp13e/pull/19) | Draft; integration layer. Keep Oracle as the federation/governance home rather than duplicating its registry and authority model here. |
| CHIRP federation/reverse references | [PR #23](https://github.com/abbotkinney/rp13e/pull/23) | Draft; intentionally leave this integration to its existing owner/workstream and reconcile it with Venice Oracle. |
| RP-13E Android/Wio companion, RPRL, RPFS, x256/SipHash experiments | [branch](https://github.com/abbotkinney/rp13e/tree/feature/android-wio-companion) | Preserved on branch; not integrated into main. Experimental crypto profiles must not be conflated. |
| Authenticated SX1262 integration | [PR #15](https://github.com/abbotkinney/rp13e/pull/15) | Draft; hardware integration remains unverified. |
| LWeb machine runtime, identity, revocation, enrollment | [PRs #5–#12](https://github.com/abbotkinney/rp13e/pulls) | Draft stacked work; not a complete deployed service. |

## 4. Important experimental-profile distinction

The Android/Wio branch contains more than one experimental authentication
artifact. The x256 reference runtime uses a keyed BLAKE2s-derived short tag;
the separate SipHash-2-4 implementation and vectors are another artifact.
They must not be treated as one interchangeable wire profile. The short
experimental tag is not a production security claim. Select and ratify one
profile, with full test vectors and a defined key/replay lifecycle, before
making it normative.

## 5. R-LINK deployment gaps

Even after PR #13, R-LINK should remain local/private until these are closed:

- Real adapter implementations and hardware-level transport verification.
- Complete input/schema validation and bounded resource handling.
- Authenticated gateway identity and authorization for every ingestion and
  subscription path.
- Inventory expiry, durable idempotency, retry semantics, and receipt meaning.
- Privacy review and explicit policy for telemetry retention and exposure.
- Independent RF/regulatory validation; R-LINK must not take over the
  underlying radio stack's channel-access authority.

## 6. Recommended implementation order

1. Freeze RP-13E v2 wire and binary table specifications without changing the
   established 13-byte inner frame or inventing new opcodes.
2. Choose one authenticated envelope profile and specify key provisioning,
   replay state, sender binding, anti-downgrade, and revocation.
3. Design and implement the security-peer table and receiver admission path
   in one reference runtime.
4. Freeze RPAT/RPEX/anchor binary fixtures and build the deterministic bundle
   generator.
5. Port the same vectors and behavior to JavaScript and C99, then the ESP32
   target; make CI execute all of them.
6. Integrate R-LINK adapters against that runtime while preserving the
   single-owner radio/MAC boundary.
7. Keep CHIRP federation/governance reconciliation with Venice Oracle as a
   separate integration boundary.

## 7. Current readiness statement

- **R-LINK foundation:** restored to `main`; software foundation only.
- **RP-13E protocol runtime:** incomplete; not yet ready for general
  interoperable use.
- **Android/Wio companion:** preserved on a feature branch; not integrated.
- **Authenticated radio operation/public enrollment:** not authorized or
  production-ready.
- **Oracle federation integration:** separate workstream; do not duplicate it
  inside RP13E.
