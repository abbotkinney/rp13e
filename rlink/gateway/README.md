# R-LINK local gateway room

This is a no-signup, no-paid-service local deployment. It uses Python's standard library and SQLite. The static room page is served by the collector at http://127.0.0.1:8787/. The public `/api/v1/snapshot` returns aggregate-only telemetry. Detailed inventories and operator views require the room token at `/api/v1/operator/snapshot`.

## Run with Docker
From the repository root:

1. Create a room token and one token per gateway. Keep the plaintext tokens on your own devices only.
2. Store SHA-256 digests in environment variables. Example digest generation: python3 -c 'import hashlib; print(hashlib.sha256(b"replace-with-a-long-random-token").hexdigest())'
3. Set RLINK_GATEWAY_TOKEN_SHA256 to a JSON object mapping gateway IDs to token digests, e.g. {"venice-meshcore-gw":"<sha256>"}.
4. Set RLINK_ROOM_TOKEN_SHA256 to the room token digest.
5. Run docker compose -f rlink/gateway/docker-compose.yml up --build -d.

The compose file publishes only 127.0.0.1:8787. To expose it to gateway devices, bind a reverse proxy to a WireGuard interface address and require TLS plus gateway-scoped authentication. Do not publish this port to the public internet. Never put WireGuard private keys or gateway tokens in the browser or repository.

## Public and operator data boundaries

- Public `GET /api/v1/snapshot`: aggregate counts, bytes, active channels and observed transport types only. It does not return node IDs, gateway inventory, routes, spectrum samples or individual event records.
- Public `GET /api/v1/events`: only events explicitly marked `privacy_class=public`, with gateway/node identifiers removed.
- Operator `GET /api/v1/operator/snapshot` and inventory endpoints: require the room bearer token. Treat this token as an operator credential; do not distribute it in the public site.
- `POST /api/v1/channels/{channel_id}/join`: requires the room token and returns an expiring subscription credential. `GET /api/v1/events?channel=...&subscription=...` streams only that channel and excludes private payload previews.
- Message submission requires the room token and a gateway/channel/node explicitly marked send-enabled.

The current v0.2 token model is a single operator/member credential, not a multi-user account system or per-member ACL. Per-member identity and permissions are a later milestone.

## Gateway event payload
POST /api/v1/gateways/{gateway_id}/events with a gateway bearer token and JSON containing gateway metadata, nodes, channels, events and optional hardware observations. Events are validated against the normalized R-LINK field contract, and traffic counters are deduplicated by event_id. Private/redacted payload previews are removed. Every gateway report is treated as a complete inventory snapshot; nodes/channels omitted from the next report are removed, and stale inventory expires after `RLINK_INVENTORY_TTL_SECONDS` (default 300 seconds).

## Sending
The room token is entered into the page and held in memory only. POST /api/v1/messages creates an expiring outbox item. The gateway agent must poll GET /api/v1/gateways/{gateway_id}/outbox, re-authorize the destination and channel, and call its native stack. It then POSTs a receipt. The collector does not directly open BLE, KISS, RNode or radio hardware.

## Protocol constraints
- Meshtastic: Venice Bridge NodeLink wrapper supports configured-channel broadcast and node-number unicast. BLE platform code must execute NodeLink actions in order. Firmware remains MAC owner.
- MeshCore: current Venice companion state machine sends channel datagrams (flooded). The UI must not advertise per-node unicast unless a later native API capability explicitly supplies it.
- Reticulum/RNode: adapter contract expects a Reticulum shared-instance client and allowlisted destination hashes. Reticulum owns RNode and link reliability.
- Ham/KISS: callsign-gated plaintext path only; identification timing requires local operator/rule validation. Ham and private encrypted domains are never bridged.
- WireGuard: authorized gateway-to-gateway overlay and locality metadata; it is not a radio interface.
- Spectrum Intelligence only aggregates actual gateway observations. RSSI/SNR do not certify an idle channel or authorize transmit.

## Remaining deployment adapter step (not RF testing)

The collector, static UI, normalized event contract, Rust state-machine wrappers and Chirp blob client are committed. A gateway host still needs its local native adapter process to:
- drive the ordered BLE actions returned by the Meshtastic NodeLink or MeshCore McLink wrapper;
- connect a ReticulumClient implementation to that host's already-running Reticulum shared instance;
- expose its configured KISS/TNC to the optional ham adapter;
- poll the collector outbox, re-authorize every command, submit through the native stack, and return delivery receipts.

This is a software-host integration step, not a request for you to perform hardware signal tests. It cannot be truthfully marked live until a gateway process is configured with its own local device/stack endpoint. The collector intentionally has no generic direct-radio send path.

## Chirp Bridge blob connector

The Python ChirpBridgeClient calls the existing Chirp daemon's authenticated GET/PUT blob endpoints and posts normalized events to R-LINK. Configure CHIRP_BLOB_API, CHIRP_DEVICE_TOKEN, RLINK_COLLECTOR_URL, RLINK_GATEWAY_ID, RLINK_GATEWAY_TOKEN and RLINK_GATEWAY_META. The metadata must explicitly declare the native transport and any send permissions. Blob IDs must be the existing daemon's 16-character hexadecimal IDs; no new blob hash format is invented here.

## Native gateway agent

Run rlink/gateway/gateway_agent.py on the gateway host where the native adapter service is reachable. Configure RLINK_COLLECTOR_URL, RLINK_GATEWAY_ID, RLINK_GATEWAY_TOKEN, RLINK_NATIVE_ADAPTER_URL and RLINK_NATIVE_ADAPTER_TOKEN. It polls the expiring outbox and forwards each command to POST /api/v1/send on the local native adapter.

The native adapter must:
- treat message_id as an idempotency key;
- re-check destination, channel, TTL, authorization and transport capability;
- map @channel to the existing Meshtastic broadcast or MeshCore channel-datagram method only;
- map a real Meshtastic node number or Reticulum destination hash to the corresponding unicast method;
- never implement a second LoRa MAC;
- return custody only when the native stack has accepted responsibility, and delivered only with an end-to-end delivery observation;
- post later final receipts to the callback URL when the first response was only custody.

The agent reads `RLINK_GATEWAY_META` (JSON) locally, adds the stable gateway_id, and periodically posts native node/channel inventory plus normalized events to the collector. Set `RLINK_REPORT_INTERVAL` (default 15 seconds). The adapter_id in metadata must already be registered if supplied. The agent intentionally leaves transient native-adapter errors queued for retry. The native endpoint is a required deployment-specific host bridge; the worker does not emulate Bluetooth or transmit RF itself.

## Reticulum/RNode runtime adapter

The optional Reticulum native adapter is now executable code, not just a trait. On a gateway that already runs a Reticulum shared instance with its RNode interface configured:

1. Install the optional package: pip install -r rlink/gateway/requirements-reticulum.txt.
2. Set RETICULUM_CONFIG_DIR if the shared instance uses a non-default config directory.
3. Set RLINK_RETICULUM_DESTINATIONS to a JSON array of explicitly authorized 32-character destination hashes.
4. Set RLINK_NATIVE_ADAPTER_TOKEN to a long random local token.
5. Run python rlink/gateway/reticulum_native_adapter.py. It binds to 127.0.0.1:8790 by default.
6. Set the gateway agent's RLINK_NATIVE_ADAPTER_URL to http://127.0.0.1:8790 and its native adapter token to the same local token.

The adapter requires an existing shared Reticulum instance and uses RNS path lookup, identity recall, encrypted SINGLE destinations, Links, Packets and PacketReceipt delivery callbacks. It also forwards inbound link packets plus available packet RSSI/SNR into the collector. It does not instantiate a second RNode driver or MAC. Its route key is a logical Reticulum destination path, not a claim about the physical next-hop radio. It maps one configured Reticulum application/aspect to the gateway's channel ID and rejects other channel IDs. Its encrypted packet payload cap is 383 bytes; larger messages must use a higher-level chunk/blob service.


# Universal Adapter Interface v0.3

The normative contract is in `rlink/gateway/adapter_contract.py` and
`docs/RLINK-UNIVERSAL-ADAPTER-0.3.md`. Every adapter registers a manifest
with the operator-authenticated `POST /api/v1/adapters/register` endpoint.
Registration is per gateway, stable by adapter_id, revocable, and records a
SHA-256 digest of the canonical manifest. If gateway inventory includes an
adapter_id, ingest is rejected unless that adapter is active and bound to the
same gateway and transport.

A manifest must explicitly declare `mac_owned_by_gateway=true` and
`native_reliability_owned_by_gateway=true`. The normalized event envelope
includes event_id, node_id, channel_id, direction, observed_at, payload_bytes
and delivery_state. Receipts distinguish custody from delivered.

## Meshtastic host process

Install the optional client with `python -m pip install meshtastic` on the gateway host. Set
`RLINK_NATIVE_DRIVER=meshtastic`, `RLINK_TRANSPORT=meshtastic`, and either
`RLINK_MESHTASTIC_PORT` or `RLINK_MESHTASTIC_HOST`. Set a 24+ character
`RLINK_NATIVE_ADAPTER_TOKEN`. Run
`python rlink/gateway/native_host_gateway.py`. The process uses the
Meshtastic Python client's native SerialInterface/TCPInterface and sendText;
the firmware remains MAC owner. RX payload previews default to redacted;
set `RLINK_MESHTASTIC_PRIVACY_CLASS=community` only when the channel's
participants have consented to display message text in the room.

## MeshCore host process

Install the official native client with `python -m pip install meshcore`.
Set `RLINK_NATIVE_DRIVER=meshcore`, `RLINK_TRANSPORT=meshcore`, a
`RLINK_MESHCORE_PORT` (serial), `RLINK_MESHCORE_HOST` plus
`RLINK_MESHCORE_TCP_PORT`, or `RLINK_MESHCORE_BLE_ADDRESS` (optionally
`RLINK_MESHCORE_BLE_PIN`). The host service uses the official `meshcore_py`
client for contacts, channel inventory, channel messages, direct contact
messages, incoming events and ACK observation. It advertises unicast only
through contact public keys; channel broadcasts use the native channel index. The adapter enforces MeshCore's native 133-character text-message limit; keep the registered max_payload_bytes at the collector's configured byte ceiling (180 by default).
Direct messages are marked private and never exposed in the room chat stream.
Channel message previews are redacted unless
`RLINK_MESHCORE_PRIVACY_CLASS=community` is deliberately set. The Companion
bridge implementation remains an optional fallback when no native connection
setting is supplied. The native stack owns BLE/serial framing, path behavior,
flood policy and radio scheduling.

## KISS/AX.25

`kiss_ax25_gateway.py` implements KISS escaping and AX.25 UI/no-layer-3
frames. RX accepts printable plaintext only. TX is disabled by default and
requires an explicit station callsign, allowlisted destination, a local
operator TX enable and local native adapter authorization. Ham traffic is
never routed to/from another transport or another KISS gateway; encrypted
payloads and automatic cross-transport forwarding are rejected. The KISS TNC
owns channel access and AX.25 link behavior. Operator must independently
configure callsign, identification, permitted frequencies/power and all
applicable amateur-radio rules.

## Registration

The operator uses the room token to POST a JSON body containing the manifest
to `/api/v1/adapters/register`. The returned manifest_sha256 is the stable
registration fingerprint. `GET /api/v1/adapters` lists registrations;
`POST /api/v1/adapters/{adapter_id}/revoke` revokes one. Registration does
not enable TX or public access. Gateway-specific send_enabled, channel and
node permissions still gate delivery.

## Routing and intelligence

The v0.3 collector chooses among gateways that advertise the destination node,
matching channel, and send permission. It ranks recent delivery observations
using smoothed success rate, latency, hop count and freshness; absent history
gets a neutral prior and a small local-gateway preference. The chosen gateway
receives the expiring outbox item. Cross-transport routing is off by default
(`RLINK_ALLOW_CROSS_TRANSPORT=1` is an explicit operator override); KISS/AX.25
is excluded from cross-gateway and cross-transport relay. Route decisions are
auditable at `GET /api/v1/routes/decisions`; aggregate traffic intelligence is
at `GET /api/v1/traffic/intelligence`. RSSI/SNR and traffic density are
observations, not channel-clear or transmit authorization.


## Adapter registration CLI

Create a manifest JSON file on the gateway host using the fields in
`docs/RLINK-UNIVERSAL-ADAPTER-0.3.md`. Then set `RLINK_ROOM_TOKEN` locally
and run:

```sh
python rlink/gateway/register_adapter.py ./my-gateway-manifest.json
```

The token is read from the local environment and is never written to the
manifest. The collector returns the canonical manifest digest. Revoke with
`POST /api/v1/adapters/{adapter_id}/revoke` using the same operator credential.


## KISS/AX.25 host service

Connect the TNC's KISS TCP endpoint to the gateway host. Set
`RLINK_HAM_CALLSIGN`, `RLINK_KISS_HOST`, `RLINK_KISS_PORT`,
`RLINK_HAM_DEST_ALLOWLIST`, `RLINK_NATIVE_ADAPTER_TOKEN` and the gateway
agent variables. Run `python rlink/gateway/kiss_ax25_host.py`. Receive-only
is the default. To enable local TX, an operator must deliberately set
`RLINK_HAM_TX_ENABLED=1` and provide a 24+ character
`RLINK_HAM_OPERATOR_TX_TOKEN`; the adapter still restricts destinations to
the callsign allowlist and accepts printable plaintext only. Set
`RLINK_GATEWAY_META` with `transport:"ham-kiss"`,
`send_enabled:true`, `operator_tx_gate:true`, `encrypted_payloads:false`,
and `automatic_cross_transport_forwarding:false` only when that local
operator authorization is in place. Do not route ham traffic to another
gateway or transport. Verify all station identification and operating
requirements independently before any transmission.
