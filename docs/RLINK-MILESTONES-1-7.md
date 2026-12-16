# R-LINK Milestones 1–7 — software integration status

**Scope:** software integration, repository builds, and gateway API work only. No hardware RF/signal tests are included or claimed.

| Milestone | Software deliverable | Status |
|---|---|---|
| 1. Foundation and MAC ownership | C ABI, Rust adapter contracts, per-interface authority validation, transport/interface registries | Implemented in branch; no duplicate MAC is introduced |
| 2. Route learning and backpointers | Delivery-observation learner, expiry/revocation, loss/latency/airtime EWMA, backpointer candidates, multi-transport selector bridge | Implemented with unit tests; consumes authenticated gateway receipts |
| 3. Compression intelligence | RP13 atom/RPEX demo-table lookup, profile selection, dictionary/version/fingerprint matching, MTU check, raw fallback | Implemented as deterministic policy; current RP13E binary tables remain demo fixtures, not normative wire format |
| 4. Venice Bridge transport integration | Vendored Venice NodeLink, MeshCore companion, beacon, ham and KISS modules; Meshtastic broadcast/unicast wrapper; MeshCore channel-datagram wrapper | Concrete PacketBoundary implementations for NodeLink and McLink; platform BLE host still needs to drive returned actions |
| 5. Reticulum/RNode and ham adapters | Reticulum shared-instance client trait with destination allowlist and delivery-observation API; optional callsign-gated KISS/AX.25 adapter | Executable shared-instance RNS adapter with allowlist and PacketReceipt callbacks; ham/KISS encoder and callsign policy implemented; live TNC remains host-specific |
| 6. Chirp Bridge application gateway | Chirp message-kind mapping, authenticated blob interface, Python client for existing Chirp daemon blob endpoints, gateway event/outbox API, local collector, stateless dashboard, Docker packaging | Collector, expiring outbox relay, local Chirp blob client and Reticulum native endpoint implemented; BLE/KISS host adapters remain deployment-specific |
| 7. Spectrum intelligence | Read-only observed-channel aggregation, RSSI/SNR/airtime/source/confidence capture, gateway telemetry ingestion and UI | Implemented; no scanner, no idle-channel certification, no transmit authorization |

## Network room

- Single static index page: `rlink/ui/index.html`.
- Standard-library collector and SQLite: `rlink/gateway/collector.py`.
- Docker build and Compose: `rlink/gateway/Dockerfile`, `rlink/gateway/docker-compose.yml`.
- API contract: `rlink/api/openapi.yaml` and `rlink/api/README.md`.
- Traffic events are deduplicated by event ID; channels and presets rank by rolling 60-second message/byte counts.
- Gateway inventory is authenticated and carries overlay, locality, node list and receive/send permissions.
- Room send token is entered into the page and kept in memory only. The collector creates expiring outbox items; the gateway must re-authorize and deliver using its native stack.
- Private message previews are redacted. WireGuard secrets are never sent to the browser.

## Transport constraints

- Meshtastic firmware owns the radio MAC and channel scheduling. R-LINK queues packets through the existing Venice Bridge NodeLink state machine.
- MeshCore firmware owns the radio MAC. The integrated Venice Bridge companion state machine currently exposes flooded channel datagrams; node-unicast is not advertised unless a native capability is added.
- Reticulum owns its links, route selection, retries and RNode interface. R-LINK's Reticulum adapter consumes delivery observations and allowlisted destination hashes.
- Ham/KISS is plaintext and callsign-identified. The adapter requires operator authorization and forbids bridging ham traffic to private encrypted networks.
- WireGuard is an authenticated IP overlay between gateways, not a LoRa transport or a second MAC.
- Direct SX126x remains disabled until a separately approved, verified device/jurisdiction profile and single-owner MAC are configured.

## Verification truth

- Previous baseline CI run 37: 11 Rust tests passed; Clippy found one manual-div-ceil warning, corrected afterward.
- New integration CI run 103 compiled far enough to reveal a missing Venice beacon module reference in MeshCore tests. The module has since been added and the reference corrected.
- A fresh full CI run against the latest branch head is still required; do not mark the current integration build green until the new Rust, Clippy, Python API, registry and C99 checks all complete.
- Python collector tests cover authenticated gateway ingest, privacy redaction, outbox delivery and route receipts.
- No live Bluetooth, LoRa, Reticulum/RNode, KISS/TNC, WireGuard peer or spectrum-sensing test is claimed.
- The work remains on `feat/rlink-foundation` and PR #13 is draft; it is not merged.
