# RP13 Unified Engine — Recovery & Implementation Inventory

Snapshot: 2026-12-22  
Source inventory: abbotkinney/rp13e main and identified draft work  
Integration destination: https://github.com/abbotkinney/RP13

## 1. Unified direction

RP13 is the umbrella name for the unified engine. It contains the RP13 iterations and the useful capabilities recovered from RP13E as one smart system. Product, engine, adapter, and profile names may evolve without changing the overall RP13 identity.

This repository is a recovery and provenance source. It is not a parallel engine. Source code and experiments are integrated into RP13 by capability, with their origin and verification evidence retained.

This inventory replaces the earlier framing of RP13E as a separate protocol implementation with a standalone set of project mandates. It records what exists, what can be recovered, and what still needs engineering work.

## 2. Main-branch inventory

The recursive Git tree for RP13E main at this snapshot contains 100 tracked files. The main repository includes:

| Area | Present in main | Recovery assessment |
|---|---|---|
| R-LINK interfaces | C headers for transport, route, spectrum, compression and gateway | Recover interface contracts and reconcile them with RP13 modules |
| R-LINK tables | Transport, interface, MAC ownership, adapter, route, spectrum, gateway, dictionary and compression schemas/registries | Recover after schema and identifier reconciliation |
| R-LINK Rust | Adapter, routing, learning, compression, spectrum and Reticulum modules | Review and port useful logic into RP13's existing transport/topology architecture |
| R-LINK gateway | Python collector, SQLite, outbox, gateway agent, Reticulum/RNode adapter and tests | Recover gateway functions; review identity, authorization, retention and delivery semantics |
| LoRa Room | Static dashboard and Docker deployment | Recover as an RP13 operations interface if it fits the unified UI |
| Anycast | Profile document, registry entry and JSON vectors | Recover as optional service dispatch after 14-byte/MNP compatibility is resolved |
| Table fixtures | Anchor, atom and JSON-encoded table demo generator | Recover the useful data and generator; RPEX binary format is not frozen |
| CHIRP reference | Vocabulary, event mapping, bridge client and reference snapshots | Preserve provenance; reconcile ownership with existing CHIRP/Venice work |
| PlatformIO configuration | Configuration and prebuild helper | Inspect against actual board sources and RP13 firmware; configuration alone is not a verified firmware build |

## 3. Draft and branch recovery sources

| Source | Current state | Useful material | Integration notes |
|---|---|---|---|
| PR #15 | Open, draft, unmerged | Ed25519 identity, X25519 session establishment, directional XChaCha20-Poly1305, replay sequence, SX1262 and R-LINK work | Latest CI must be checked; host tests use callbacks and do not establish production crypto or physical RF |
| PR #18 | Open, draft, unmerged | Transport-independent envelope, qualification and admission concepts, Rust parsing and vectors | Keep the logical envelope optional; do not add a competing mandatory RP13 wire header |
| PR #14 | Draft recovery source | R-LINK adapter/gateway stabilization | Compare against merged PR #13 foundation |
| PR #16 | Draft recovery source | Universal gateway work | Merge only the unique gateway functionality into RP13's gateway owner |
| PR #19 | Draft recovery source | HR, Oscar and RTile integration | Keep federation/governance ownership with its existing home |
| PR #23 | Draft recovery source | CHIRP federation and reverse references | Reconcile with Venice Oracle rather than creating duplicate authority |
| Android/Wio companion branch | Preserved feature branch | RPRL, RPFS, x256, SipHash experiments and device integration | Keep crypto experiments distinct; audit full source before choosing a profile |

PR #13 is already merged into RP13E main and supplies the R-LINK foundation and standalone LoRa Room. Its merge does not make all R-LINK adapters production-ready.

## 4. Security and session recovery

The repository contains multiple generations of security work:

- Earlier x256 experimental profile: keyed BLAKE2s-derived short tag, counter/replay and downgrade checks.
- Separate SipHash-2-4 implementation and vectors on the Android/Wio companion branch.
- PR #15 session proposal: Ed25519 identity, ephemeral X25519 agreement, transcript-bound directional keys, XChaCha20-Poly1305, sequence/replay handling and SX1262 integration.
- PR #18 envelope/admission proposal: transport-independent framing and qualification/admission concepts.

These are not one interchangeable security design. RP13 should recover the strongest coherent implementation after source review, then bind it to the unified receiver. The base RP13 frame remains separate from optional session or transport protection.

Open implementation work includes peer-security storage, key provisioning and rotation, durable or bounded replay state, downgrade behavior, identity-to-session binding, capability enforcement, revocation, failure handling, and cross-runtime vectors. No complete production RP13E authenticated receiver is present on this repository's main branch.

## 5. Transport, VPN and hardware inventory

### Present in this repository

- Reticulum/RNode gateway adapter source and tests.
- R-LINK transport and MAC ownership contracts.
- SX1262 integration work in PR #15.
- Transport and link schemas for MTU, capabilities, route policy and spectrum observations.
- Reference Venice Bridge link modules including beacon, KISS, MeshCore and node-link source.

### Not established by the main-branch tree

The current 100-file main tree does not contain an identifiable standalone WireGuard/VPN implementation, a Tailscale integration, or the separate SipHash source/vector files described in the recovery history. SipHash is referenced as branch work, not present in the current main file inventory.

This is a repository-scope observation, not a claim that those assets do not exist elsewhere. The user's Google Drive contents have not been accessible in this session, so VPN, SIP, WireGuard, Tailscale, OpenVPN, IPsec, board archives and other external source packages have not yet been audited.

## 6. Wire and engine reconciliation

The integration target includes:
- original 13-byte RP13 base frame;
- RP13's appended MNP byte, making 14 bytes when present;
- RP13E's 13-byte inner-frame assumptions;
- experimental 19-byte x256 envelope;
- proposed R-LINK transport-independent envelope;
- Anycast's proposed use of the existing WEB_ACTION argument bytes.

These representations need one shared byte map in RP13. In particular, the security boundary must cover every byte that influences authenticated identity, routing, or action semantics. The MNP byte must not be silently discarded or left outside integrity protection if it influences a protected decision.

The Anycast proposal must be reconciled with the appended MNP byte before runtime integration. Anycast remains optional service addressing, not a global broadcast mode.

## 7. R-LINK recovery

R-LINK is a subsystem of RP13, not a separate protocol. Recover:
- transport and interface capability contracts;
- one-MAC-owner declarations;
- link and spectrum observation schemas;
- route records, policy and reverse-pointer learning;
- compression/dictionary selection inputs;
- gateway service catalog and collector;
- Reticulum/RNode adapter;
- LoRa Room UI where useful.

The current Rust foundation, Python gateway, schema validation, C header smoke test and container smoke test are software artifacts. They do not prove direct SX1262 operation, live RF, BLE, KISS, WireGuard, VPN tunneling, or over-the-air delivery.

## 8. Table and interoperability recovery

The current table demo emits anchors, atoms and a provisional JSON-encoded tables fixture. A deterministic binary RPEX layout, complete bundle generator, versioning, endianness, ordering, bounds and checksum coverage remain to be consolidated with RP13.

The old interoperability document was an acceptance target, and its broad Python/JS/C99/ESP32 matrix recorded NOT RUN. The updated interoperability sheet separates:
- source code present;
- tests currently in the source;
- tests executed on a specific revision;
- hardware evidence;
- unresolved integration work.

## 9. Recovery work to perform in RP13

1. Build a file-level import map from RP13E main, open PRs and preserved branches to RP13 destinations.
2. Reconcile the 13-byte, 14-byte MNP, and optional security-envelope byte layouts.
3. Review session/security code and choose one coherent profile.
4. Port R-LINK contracts and unique route/link intelligence into RP13.
5. Port useful gateway and Reticulum/RNode functionality into the existing RP13 gateway.
6. Recover dictionary, atom, expansion and anchor assets and freeze their deterministic formats.
7. Integrate Anycast after the packet layout and service admission model are reconciled.
8. Run unified Python, JavaScript, C99 and ESP32 conformance from RP13 and retain revision-specific evidence.
9. Audit external archives for SIP, VPN, WireGuard, Tailscale, OpenVPN, IPsec, radio drivers, board configurations, and missing protocol artifacts.

## 10. External archive access

A full Google Drive audit is still outstanding. The connected tools available in this session expose GitHub and other services, but no Google Drive file-search or download action. To include Drive in the audit, connect a Google Drive source or provide a Drive export/folder archive. The repository inventory above should not be treated as a complete inventory of the user's external project files.

## 11. Current conclusion

RP13E contains substantial recoverable work: R-LINK, gateway and Reticulum code, route/spectrum/compression structures, Anycast proposals, table fixtures, and security/session experiments. It does not contain a complete independent RP13E v2 production runtime on main.

The unified RP13 repository is the destination for the useful capabilities. RP13E's remaining value is source recovery, provenance, and validation evidence—not a second engine to maintain.
