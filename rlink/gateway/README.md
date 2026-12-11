# R-LINK local gateway room

This is a no-signup, no-paid-service local deployment. It uses Python's standard library and SQLite. The static room page is served by the collector at http://127.0.0.1:8787/ and reads /api/v1/snapshot plus /api/v1/events.

## Run with Docker
From the repository root:

1. Create a room token and one token per gateway. Keep the plaintext tokens on your own devices only.
2. Store SHA-256 digests in environment variables. Example digest generation: python3 -c 'import hashlib; print(hashlib.sha256(b"replace-with-a-long-random-token").hexdigest())'
3. Set RLINK_GATEWAY_TOKEN_SHA256 to a JSON object mapping gateway IDs to token digests, e.g. {"venice-meshcore-gw":"<sha256>"}.
4. Set RLINK_ROOM_TOKEN_SHA256 to the room token digest.
5. Run docker compose -f rlink/gateway/docker-compose.yml up --build -d.

The compose file publishes only 127.0.0.1:8787. To expose it to gateway devices, bind a reverse proxy to a WireGuard interface address and require TLS plus gateway-scoped authentication. Do not publish this port to the public internet. Never put WireGuard private keys or gateway tokens in the browser or repository.

## Gateway event payload
POST /api/v1/gateways/{gateway_id}/events with a gateway bearer token and JSON containing gateway metadata, nodes, channels, events and optional hardware observations. Traffic counters are deduplicated by event_id. Private/redacted payload previews are removed.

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

The agent intentionally leaves transient native-adapter errors queued for retry. The native endpoint is a required deployment-specific host bridge; the worker does not emulate Bluetooth or transmit RF itself.

## Reticulum/RNode runtime adapter

The optional Reticulum native adapter is now executable code, not just a trait. On a gateway that already runs a Reticulum shared instance with its RNode interface configured:

1. Install the optional package: pip install -r rlink/gateway/requirements-reticulum.txt.
2. Set RETICULUM_CONFIG_DIR if the shared instance uses a non-default config directory.
3. Set RLINK_RETICULUM_DESTINATIONS to a JSON array of explicitly authorized 32-character destination hashes.
4. Set RLINK_NATIVE_ADAPTER_TOKEN to a long random local token.
5. Run python rlink/gateway/reticulum_native_adapter.py. It binds to 127.0.0.1:8790 by default.
6. Set the gateway agent's RLINK_NATIVE_ADAPTER_URL to http://127.0.0.1:8790 and its native adapter token to the same local token.

The adapter requires an existing shared Reticulum instance and uses RNS path lookup, identity recall, encrypted SINGLE destinations, Links, Packets and PacketReceipt delivery callbacks. It also forwards inbound link packets plus available packet RSSI/SNR into the collector. It does not instantiate a second RNode driver or MAC. Its route key is a logical Reticulum destination path, not a claim about the physical next-hop radio. It maps one configured Reticulum application/aspect to the gateway's channel ID and rejects other channel IDs. Its encrypted packet payload cap is 383 bytes; larger messages must use a higher-level chunk/blob service.

## Phonecian Supervisor read-only authorization view

Optional configuration:
- `PHONECIAN_SUPERVISOR_URL`: HTTPS origin of the Phonecian Supervisor Worker.
- `PHONECIAN_SUPERVISOR_RLINK_READ_TOKEN`: dedicated read-only token (at least 32 characters) configured as the Supervisor secret with the same name. Do not use the Supervisor admin token.

The collector calls only `GET /v1/supervisor/rlink-authorizations`. It matches the returned operator-attested telemetry-node binding to an observed R-LINK node and displays `supervisor_lease_active`. Worker IDs, scopes and lease expiry are not returned in public node snapshots. A Supervisor lease is not proof of the radio node's cryptographic identity and does not authorize radio transmit, relay, enrollment or configuration. The API response explicitly reports `identity_verified=false` and `radio_privileges_enabled=false`. If the feed is not configured or unavailable, the dashboard shows that status and keeps all nodes as observations.


## Read API privacy boundary

Unauthenticated snapshot reads return aggregate counts only. Detailed snapshot,
gateway/node/channel inventory and SSE events require the room bearer token.
For browser dashboards, use a trusted same-origin reverse proxy that injects
the token from a server-side secret and overwrites any client-supplied
Authorization header. Never put the token in browser code or EventSource URLs.
The collector stores only the SHA-256 digest of the token. The public aggregate
view does not include node, gateway, channel, route, event or lease identifiers.
