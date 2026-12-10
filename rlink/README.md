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
