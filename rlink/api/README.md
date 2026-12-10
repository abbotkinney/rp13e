# R-LINK Gateway API v1

The browser is a stateless client. Gateways own device connections, queues and credentials. They publish normalized events to this API or a compatible local aggregator. The browser never opens a raw radio or WireGuard interface.

## Read endpoints
- GET /api/v1/snapshot — generated_at, gateways, nodes, channels, traffic_1m, traffic_5m, traffic_60m, recent_events, routes and capabilities.
- GET /api/v1/events — Server-Sent Events stream.
- GET /api/v1/gateways — authorized gateway directory.
- GET /api/v1/nodes?locality=...&transport=... — nodes visible through authorized gateways only.
- GET /api/v1/channels — channel/preset catalog with rolling message and byte counts.
- GET /api/v1/routes?destination=... — learned routes and backpointer evidence.

## Write endpoints
- POST /api/v1/channels/{channel_id}/join — request local subscription; not a radio transmission.
- POST /api/v1/messages — gateway_id, destination_id, channel_id, payload, expires_at, authorization_id and client_nonce. Gateway rechecks identity, destination, channel, TTL, size, transport capability and owner policy before calling its existing stack.
- POST /api/v1/gateways/{gateway_id}/events — authenticated gateway event ingest.
- POST /api/v1/gateways/{gateway_id}/receipts — delivery observations; custody is not final delivery.

## Traffic ranking
Deduplicate by event_id. Channel rankings use a rolling 60-second window and sort descending by message count, then bytes, then stable channel ID. Presets are ranked separately per transport. Offline gateways create no synthetic traffic rows.

## WireGuard gateway discovery
A WireGuard-connected gateway advertises stable gateway_id, endpoint_id, coarse locality label, transport, node inventory and permissions. The browser never receives WireGuard private keys or peer configuration. Locality is metadata voluntarily published by the gateway (for example Venice / Westside), not inferred from private traffic. Discovery is limited to authorized advertisements; no open-network scanning.

## Stack boundaries
- Meshtastic: integrate the existing Venice Bridge NodeLink BLE state machine. Platform code still executes ordered GATT actions. Meshtastic firmware owns LoRa MAC, channel scheduling, retries and link ACKs.
- MeshCore: integrate the existing companion-protocol state machine; channel datagrams and channel secrets remain MeshCore-owned and are never exposed to the browser.
- Reticulum/RNode: connect to a Reticulum shared instance or authenticated local IPC/API. Reticulum owns link routing, announces, retries and the RNode radio interface. R-LINK consumes delivery/route observations.
- Ham/KISS: optional configured KISS/AX.25 TNC gateway. Require operator-configured callsign and authorization, unencrypted ham-compatible payloads and an explicit no-bridge policy for private/encrypted community traffic. No automatic forwarding between ham and private networks.

## Delivery and privacy
A gateway reports queued, custody, delivered, failed, expired or rejected. Link ACK is not end-to-end delivery. Private payloads are omitted from public previews; only metadata and redacted previews are exported. Credentials are gateway-scoped and never embedded in the static page.

## Local reference deployment

The standard-library collector is in rlink/gateway/collector.py. It serves the static index page, SQLite traffic store, gateway event ingestion, channel rankings, spectrum observations, and expiring send outbox. Docker files are in rlink/gateway/. This runs locally with no paid hosting or account signup.

Gateway bearer tokens and the room send token are stored as SHA-256 digests in server environment variables. The page asks for the room token and keeps it in memory only. Do not put plaintext tokens, WireGuard private keys or MeshCore channel secrets in the repository or static HTML.

The collector is intentionally not a radio driver. A gateway polls its authenticated outbox and hands commands to its own existing transport adapter. It must re-check the destination and channel before sending and report custody/final delivery separately.
