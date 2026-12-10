# R-LINK

R-LINK is an independent, transport-independent mesh routing and gateway system. It can operate on its own; RP13E, Venice Bridge, Chirp Bridge and hosted services are optional integrations.

It is **not** a second mesh protocol and does not automatically own radio channel access. Each physical interface has exactly one channel-access authority. R-LINK consumes the capabilities and delivery contract exposed by that authority.

## Independent system boundary

R-LINK Core owns transport-independent identity references, routing, compression selection, backpointers, delivery observations and policy. The Universal Adapter Interface is the integration contract. Native gateway services expose Meshtastic, MeshCore, Reticulum/RNode and authorized KISS/AX.25 interfaces. The Gateway Collector stores normalized telemetry and delivery events. Venice LoRa Room is the standalone browser console. Spectrum Intelligence learns only from observations reported by gateways.

R-LINK never becomes a second radio scheduler: each gateway firmware or radio stack retains MAC, channel access, framing and native reliability ownership. R-LINK chooses gateways/routes and applies higher-level policy above that boundary.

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

The foundation branch includes:
- C contracts for transport, routing records, spectrum snapshots, compression and gateway requests;
- JSON registries for transports, channel-access ownership, adapter capabilities, route policy, gateway services, Chirp mappings, compression profiles and spectrum policy;
- a Rust core for deterministic route selection, adapter ownership validation, MTU/dictionary-aware encoding choice and LoRa airtime estimation/budgeting;
- a copied Chirp Bridge reference snapshot and a static control-deck UI. Venice Bridge is explicitly deferred and is not a runtime or build dependency.

The radio policy is receive-only by default. Live transport adapters, RF sensing, regulatory-profile provisioning and end-to-end protocol conformance remain future work.
