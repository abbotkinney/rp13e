# R-LINK

R-LINK is the transport-independent link intelligence subsystem for RP-13E and related LWeb services.

It is **not** a second mesh protocol and does not automatically own radio channel access. Each physical interface has exactly one channel-access authority. R-LINK consumes the capabilities and delivery contract exposed by that authority.

## Initial implementation scope

- Stable transport capability and link-metadata contract.
- Explicit ownership declaration for channel access and reliability.
- Adapter boundary for Meshtastic, Reticulum/RNode, direct SX126x, Wi-Fi and Ethernet.
- Route and compression policy remain above adapters.
- No changes to RP-13 v00 or the RP-13E 13-byte inner frame.

## Status

The C header under `include/rlink/` is an initial interface contract, not a complete radio driver or production routing implementation. No hardware or cross-runtime conformance is claimed.

See [architecture](../docs/RLINK-ARCHITECTURE.md) and [gateway catalog](../docs/RLINK-GATEWAY-CATALOG.md).

## Current foundation

The initial branch includes:
- C contracts for transport, routing records, spectrum snapshots, compression and gateway requests;
- JSON registries for transports, channel-access ownership, adapter capabilities, route policy, gateway services, Chirp mappings, compression profiles and spectrum policy;
- a Rust core for deterministic route selection, adapter ownership validation, MTU/dictionary-aware encoding choice and LoRa airtime estimation/budgeting;
- a copied Chirp Bridge reference snapshot and a static control-deck UI. Venice Bridge is explicitly deferred and is not a runtime or build dependency.

The radio policy is receive-only by default. Live transport adapters, RF sensing, regulatory-profile provisioning and end-to-end protocol conformance remain future work.


## Envelope, admission and status-display contracts

The R-LINK core now has an initial Rust structural parser for the existing RP13 13-byte frame and experimental RP13E x256 19-byte wrapper, an evidence-gated admission qualification evaluator, and a hardware-independent status-display event interface.

These modules do not implement cryptographic verification, production key management, durable replay state, or physical display drivers. The x256 tag remains experimental and is not approved for semi-public enrollment.

Design documents:
- [Deterministic envelope and compatibility](../docs/RLINK-DETERMINISTIC-ENVELOPE-V1.md)
- [Admission and capability qualification](../docs/RLINK-ADMISSION-AND-CAPABILITY-QUALIFICATION-V1.md)
- [Semi-public enrollment security gates](../docs/RLINK-SEMI-PUBLIC-ENROLLMENT-V1.md)
- [LWeb and display integration](../docs/RLINK-LWEB-AND-DISPLAY-INTEGRATION-V1.md)
- [Implementation status](../docs/RLINK-IMPLEMENTATION-STATUS-V1.md)


Integration milestone work is tracked in `docs/RLINK-HR-OSCAR-RTILE-LWEB13-INTEGRATION-V1.md`.
