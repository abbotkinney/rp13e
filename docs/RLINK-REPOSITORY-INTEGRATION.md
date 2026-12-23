# R-LINK Repository Integration Map

**Status:** architecture and reference-source integration; no live radio transport has been enabled.

## Responsibility boundaries

| Project | Owns | Does not own |
|---|---|---|
| Venice Bridge / Spectrum intelligence | Radio capability inventory, legal/owner policy inputs, channel observations, airtime budgets, radio health | RP13 message meaning or global route policy |
| Chirp Bridge | Local transceiver-facing network core, local daemon/API, device-facing PWA, content/blob services, protocol adapters | RP13 identity semantics or cross-transport route scoring |
| R-LINK | Adapter contracts, link metrics, route learning and selection, payload/MTU-aware compression choice, service discovery across transports | A competing MAC for an interface already managed by another stack |
| RP13 unified engine | Compact messages, identity/admission, permissions, reverse-pointer/table semantics, authenticated application frames | Radio scheduling or hardware tuning |

## Existing work reused

### Chirp Bridge
- PWA: `rlink/reference/chirp-bridge/index.html` is the preserved user-interface starting point.
- Router: `rlink/reference/chirp-bridge/crates/cb-router/src/lib.rs` supplies the current message-kind list, COBS framing and subject-hash reference.
- Tables: `.../tables.rs` contains band labels only.
- Daemon: the copied Axum entry point, SQLite-backed device enrollment/revocation and blob API, ESC/POS and MBTiles modules provide a local-service starting point. The existing daemon remains a separate application service, not an R-LINK radio transport.
- Current router message kinds should be mapped into R-LINK gateway service families, not copied as a second competing registry.

### Venice Bridge
- `rlink/reference/venice-bridge/lora_link/src/gate.rs`: airtime estimation and priority budget. Adapt as a pluggable policy component, never as a second scheduler when Meshtastic/Reticulum/LoRaWAN already owns channel access.
- `wire.rs` and `node_link.rs`: Meshtastic protobuf subset and Bluetooth session boundary.
- `meshcore.rs`: MeshCore companion-protocol boundary.
- `beacon.rs`: compact SOS beacon and acknowledgement example.
- `ham.rs`: separate plaintext amateur-radio domain and no-bridging guard.
- `kiss.rs`: KISS/AX.25/APRS integration path.

## Adapter composition

A physical interface is registered once. A transport adapter may expose it to R-LINK, while the selected underlying stack remains the sole channel-access authority. Example: a Meshtastic Bluetooth adapter transports application frames to a Meshtastic node; R-LINK does not add its own LoRa CSMA/TDMA/ACK/retry layer.

The direct SX126x adapter is different: only if no external MAC/mesh stack owns that radio may a separately selected R-LINK MAC implementation control channel access.

## Wire compatibility

- Keep RP-13 v00 frozen.
- Keep the RP13 base semantics intact while integrating extensions and security through the unified receiver.
- Chirp Bridge's own 13-byte header is a separate format. Never reinterpret it as an RP13 frame.
- Adapter-specific framing is outside the RP13 base frame and must be explicitly identified by the adapter.
