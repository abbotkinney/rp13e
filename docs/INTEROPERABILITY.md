# RP13 Unified Engine — Interoperability & Integration Status

System identity: RP13 — Unified Engine  
Source repository: abbotkinney/rp13e  
Integration destination: https://github.com/abbotkinney/RP13  
Snapshot: 2026-12-22

## 1. One unified RP13 system

RP13 is the umbrella identity for the unified engine. The RP13 iterations and the useful capabilities developed in RP13E are being brought together as one smart system.

The production name of an individual engine, profile, adapter, or product may change. That does not change the overall system identity: RP13 is the unified engine and owns the shared execution and interoperability model.

RP13E is treated as a source of implementation, research, specifications, vectors, and history for consolidation. It is not a parallel engine or a separate product protocol that nodes must select.

## 2. Integration model

| Capability | Unified RP13 destination | RP13E source material | Current evidence |
|---|---|---|---|
| Frame codec and execution | RP13 core receiver and state engine | RP13E inner-frame and receiver proposals | RP13 main already owns the canonical engine; RP13E's full v2 runtime is not present |
| MNP and topology | RP13 topology, peer and route state | Reverse-pointer and routing concepts; R-LINK route records | RP13 owns the unified topology path; exact field mapping is an integration task |
| Authentication and peer admission | RP13 security/admission subsystem | PR #15 session work, PR #18 envelope/admission work, Android/Wio experiments | Valuable draft work; no complete production RP13E receive path in this repository's main |
| Replay and downgrade handling | RP13 security/admission subsystem | Experimental counters, session sequence and downgrade checks | Design and branch code exist; durable replay and complete receiver integration remain open |
| Transport and link intelligence | RP13 transport subsystem | R-LINK C contracts, Rust foundation, adapter and gateway code | Foundation merged to RP13E main; not complete live adapter or RF validation |
| Radio and hardware | RP13 hardware adapters | SX1262 work in PR #15 and R-LINK adapter material | Draft / integration work; no physical radio validation claimed |
| Spectrum and link quality | RP13 link intelligence | RSSI/SNR observations, link metrics, spectrum schemas and aggregation | Software schemas and aggregation exist; hardware measurements are not established by these files |
| Compression and dictionaries | RP13 codec/resource subsystem | Compression profiles, dictionary registry, RPAT/RPEX plans and table fixtures | Candidate structures exist; complete deterministic binary RPEX format is not frozen |
| Anycast services | RP13 application/service dispatch | Anycast action profile and vectors | Profile proposal exists; runtime dispatch is not demonstrated and layout needs MNP reconciliation |
| Gateway and local services | RP13 gateway subsystem | Collector, SQLite store, outbox, gateway agent, Reticulum adapter, LoRa Room | Software foundation and tests exist; public production service readiness is not established |
| Interoperability | RP13 shared conformance suite | Anycast vectors, R-LINK checks and cross-runtime acceptance target | R-LINK checks exist; broad RP13 cross-runtime matrix remains incomplete |

## 3. Wire and compatibility picture

The current RP13 repository keeps the original 13-byte base frame and has an appended MNP-byte path, giving a 14-byte packet when the MNP extension is present.

RP13E material in this repository uses several different descriptions:
- a 13-byte inner RP13 frame;
- an experimental 19-byte outer profile around a 13-byte inner frame;
- proposed transport-independent R-LINK envelopes;
- Anycast encoded in the existing eight-byte WEB_ACTION argument field.

These are not automatically interchangeable. The unified RP13 integration needs one byte-exact compatibility map covering the 13-byte base, the appended MNP byte, and any authenticated or encrypted transport/session wrapper. The map must identify exactly which bytes are authenticated, encrypted, replay-protected, routed, and passed to the RP13 receiver.

No RP13 base-frame change is implied by the R-LINK envelope proposal. The MNP extension is an RP13 integration concern and must not be dropped or overwritten by importing an RP13E 13-byte-only assumption.

## 4. Anycast status

The anycast-action-v1 proposal uses WEB_ACTION and assigns bytes 5–6 to a service destination, with bytes 7–12 as a six-byte service argument. It selects the profile through a locally provisioned action schema, rather than guessing from payload bytes.

This is a useful service-addressing capability, not general broadcast. The current repository contains the proposal, registry entry, and vector. It does not demonstrate a complete runtime handler or cross-runtime conformance.

The profile must be reconciled with the current RP13 14-byte MNP-extended packet before integration. In particular, the existing eight-byte action argument and appended MNP byte must retain their distinct meanings.

## 5. Security integration status

Security-related source material includes:
- PR #15: Ed25519 peer identity, ephemeral X25519 session establishment, directional XChaCha20-Poly1305 keys, sequence/replay handling, SX1262 and R-LINK integration.
- PR #18: transport-independent envelope and admission/qualification foundation.
- The Android/Wio companion branch: earlier x256 and SipHash experiments and related device work.

These are distinct artifacts, not one already-completed production security system. PR #15 and PR #18 are draft, unmerged pull requests. The experimental x256 short-tag profile is not a production security profile. The PR #15 description reports host C99 tests and compile checks, but its latest revision still needs current CI verification; it does not claim physical RF or production key provisioning.

The unified RP13 security integration needs a selected, reviewed profile and a complete receive path for identity binding, authentication, replay state, downgrade handling, capability checks, key lifecycle, and revocation. Encryption/session protection can be carried as a security capability without silently changing the RP13 base frame.

## 6. Cross-runtime conformance matrix

The previous RP13E matrix was an acceptance target and recorded broad categories as NOT RUN. This updated matrix separates source presence from demonstrated conformance.

| Area | Python | Browser JS | C99 host | ESP32 | Current status |
|---|---|---|---|---|---|
| RP13 13-byte base codec | Existing RP13 implementation | Existing RP13 implementation | Existing RP13 implementation / tests | Firmware paths vary | Owned by RP13; re-run unified suite after integration |
| RP13 14-byte MNP extension | RP13 support and tests exist | RP13 support and tests exist | Helper and tests exist | Board/runtime integration to verify | RP13 source exists; complete cross-runtime evidence needs current run |
| RP13E Anycast parsing and dispatch | No complete runtime shown here | No complete runtime shown here | No complete runtime shown here | No complete runtime shown here | Proposal and vectors only |
| Authentication/session | Draft branch work | No complete integrated runtime shown | Draft host tests | ESP-IDF integration draft | Not production-integrated |
| Replay and downgrade | Experimental / draft work | Incomplete | Draft tests | Incomplete | Not end-to-end conformance |
| R-LINK route and adapter foundation | Gateway and table tooling | Dashboard/UI | C interface smoke test | Adapter/hardware work incomplete | Software foundation present |
| RSSI/SNR and spectrum | Schema/aggregation and gateway observations | Dashboard data | Interface contracts | Driver branch work | No physical RF validation |
| RPAT/RPEX deterministic expansion | Demo fixtures and proposals | Not complete | Not complete | Not complete | Binary format and parity remain open |
| Gateway collector | Python tests and CI checks | LoRa Room dashboard | Header smoke test | Not a firmware gateway | Software checks present |
| Physical LoRa / SX1262 operation | Not established | Not applicable | Not applicable | Not established | Hardware validation open |

A conformance result should be reported with the exact source revision, test command, runtime, and retained output. A specification, vector file, or planned directory is not itself a passing test.

## 7. Tables and binary assets

The current table demo emits:
- anchors.bin — packed anchor coordinates;
- atoms.bin and atoms.index.json — atom payload and index;
- tables.bin — provisional JSON-encoded expansion-rule fixture.

The demo is not a frozen RPEX binary contract. The binary layout, byte order, record ordering, bounds, and checksum coverage still need to be aligned with the canonical RP13 resource/codec implementation. CRC compatibility fingerprints are not cryptographic authentication.

## 8. R-LINK integration

R-LINK is the transport and link-intelligence subsystem within unified RP13. Its current repository foundation includes:
- C interfaces for transport, route, spectrum, compression, and gateway requests;
- JSON registries and schemas for adapters, MAC ownership, routes, services, spectrum and compression;
- a Rust foundation for adapter ownership, route selection, encoding choice and airtime estimation;
- Python gateway collector, SQLite store, outbox, gateway agent and Reticulum/RNode adapter;
- a standalone LoRa Room dashboard and local container setup.

A physical interface has one channel-access authority. Existing stacks such as Meshtastic, LoRaWAN or Reticulum retain the MAC/reliability functions they already own; RP13's R-LINK integration consumes their declared capabilities instead of competing with them.

The current R-LINK CI checks software tests, table validation, Python checks, C header syntax and a container smoke test. They do not establish hardware/RF, BLE, live Reticulum, KISS, WireGuard, or over-the-air operation.

## 9. Integration inventory and next work

1. Compare RP13E source and draft PRs against the current RP13 engine, recording file-level provenance and destination.
2. Reconcile the 13-byte base and appended MNP byte with every RP13E envelope, Anycast and security profile.
3. Select and integrate one coherent security/session design; keep earlier experiments as historical alternatives.
4. Port R-LINK interfaces and implementations into RP13's existing transport/topology architecture without creating a second engine or MAC owner.
5. Reconcile RPAT/RPEX and dictionary formats with the RP13 codec and resource manager.
6. Implement Anycast only after the packet layout, service schema and admission path agree.
7. Consolidate vectors and tests into the RP13 conformance suite and run the same cases across supported runtimes.
8. Record physical board, radio, VPN, and gateway validation separately from software checks.

## 10. Source links

- RP13 unified engine: https://github.com/abbotkinney/RP13
- RP13E source repository: https://github.com/abbotkinney/rp13e
- R-LINK foundation PR #13: https://github.com/abbotkinney/rp13e/pull/13
- Authenticated sessions / SX1262 PR #15: https://github.com/abbotkinney/rp13e/pull/15
- R-LINK envelope / admission PR #18: https://github.com/abbotkinney/rp13e/pull/18
- Android/Wio companion branch: https://github.com/abbotkinney/rp13e/tree/feature/android-wio-companion
