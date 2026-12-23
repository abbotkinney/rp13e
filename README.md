# RP13 — Unified Engine

This repository is a source archive and integration workbench for capabilities being consolidated into the unified RP13 engine in https://github.com/abbotkinney/RP13.

## Unified system identity

RP13 is the umbrella name for the unified engine. It brings together the RP13 iterations and their compatible capabilities as one smart system: frame handling, deterministic execution, peer identity and admission, MNP topology, LWeb resources, transport/link intelligence, services, gateways, and interoperability.

The production name of an individual engine, profile, adapter, or product may change over time. Those names do not create separate protocol authorities or separate engines. RP13 remains the overall unified system name.

RP13E is therefore not a parallel engine that users or nodes select instead of RP13. Its useful implementations, experiments, specifications, and history are being reviewed and integrated into RP13 by capability.

## What this repository contains

- R-LINK foundation: transport and link abstractions, adapter ownership contracts, route and spectrum data, Rust foundations, gateway collector, Reticulum/RNode integration, and LoRa Room.
- Service addressing: an Anycast action proposal and vectors. This is an optional application capability whose layout still needs reconciliation with RP13's appended MNP byte.
- Security research: preserved session, authentication, replay, downgrade, and hardware work on draft pull requests and feature branches. These are not all integrated or production-ready.
- Interoperability material: candidate vectors, deterministic table formats, and cross-runtime acceptance targets.
- Reference material: CHIRP and Venice Bridge snapshots and integration research. Reference snapshots are not automatically active runtime dependencies.

## Current integration position

The current RP13 repository retains the original 13-byte RP13 base frame and has an appended MNP-byte path, producing a 14-byte packet where that extension is present. RP13E documents and older experiments often assume a 13-byte inner frame. These representations are being reconciled at the RP13 integration boundary and are kept distinct until their byte layouts agree.

The R-LINK foundation is present on this repository's main branch from PR #13. It is a software foundation, not evidence of completed radio drivers, live RF operation, or full cross-runtime conformance.

PR #15 contains draft authenticated-session and SX1262 integration work. PR #18 contains draft envelope and admission work. Both remain separate review sources until their APIs, security design, and tests are reconciled with the unified RP13 receiver.

## Interoperability and recovery

- Unified RP13 interoperability and integration status: docs/INTEROPERABILITY.md
- Recovery and implementation inventory: docs/RECOVERY-AND-IMPLEMENTATION-GAPS.md
- R-LINK architecture: docs/RLINK-ARCHITECTURE.md
- R-LINK build status: rlink/BUILD-STATUS.md
- Anycast action profile: docs/ANYCAST-ACTION-V1.md

These documents describe current evidence, integration candidates, and unresolved engineering work. They are an engineering inventory for the unified RP13 effort.

## Repository role

Use this repository to inspect and recover RP13E-era work, track its provenance, and identify what should be integrated into RP13. The canonical unified engine and its active implementation live in RP13.

No source is considered integrated into RP13 solely because it exists here or in a draft pull request. Integration status is recorded in the interoperability and recovery documents.
