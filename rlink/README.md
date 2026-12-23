# R-LINK

R-LINK is the transport-independent link intelligence subsystem for the unified RP13 engine and its LWeb services.

It is **not** a second mesh protocol and does not automatically own radio channel access. Each physical interface has exactly one channel-access authority. R-LINK consumes the capabilities and delivery contract exposed by that authority.

## Initial implementation scope

- Stable transport capability and link-metadata contract.
- Explicit ownership declaration for channel access and reliability.
- Adapter boundary for Meshtastic, Reticulum/RNode, direct SX126x, Wi-Fi and Ethernet.
- Route and compression policy remain above adapters.
- The existing RP13 base frame remains the shared foundation; extensions and transport/session wrappers are reconciled by the unified engine.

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
