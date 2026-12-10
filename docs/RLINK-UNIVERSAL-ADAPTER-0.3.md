# R-LINK Universal Adapter Interface 0.3

Status: implemented software contract and collector registration API; hardware and external Companion/TNC interoperability remain unverified.

## 1. Ownership boundary

An adapter is a host-side integration to one native gateway. The gateway firmware,
native client or TNC remains the sole owner of channel access, MAC scheduling,
framing, retries and link acknowledgements. R-LINK selects a gateway/route above
that layer. An adapter MUST declare:

- `mac_owned_by_gateway: true`
- `native_reliability_owned_by_gateway: true`

R-LINK MUST NOT synthesize a second MAC, interpret a relay acceptance as end-to-end
delivery, or silently bridge traffic across transports.

## 2. Manifest

The canonical manifest is JSON with these required fields:

| Field | Meaning |
|---|---|
| `adapter_id` | Stable, unique adapter identifier |
| `gateway_id` | Stable gateway identity; one active adapter per gateway |
| `name`, `version` | Human name and implementation version |
| `transport` | meshtastic, meshcore, reticulum-rnode, ham-kiss or wireguard-gateway |
| `native_stack` | Native firmware/client/TNC owning the link |
| `capabilities` | Subset of receive, send, unicast, broadcast, channel_datagrams, delivery_receipts, spectrum_observations, node_inventory |
| `max_payload_bytes` | Adapter's declared upper bound (1..65535) |
| `mac_owned_by_gateway` | Must be true |
| `native_reliability_owned_by_gateway` | Must be true |

KISS/AX.25 manifests must additionally declare `encrypted_payloads:false`,
`automatic_cross_transport_forwarding:false`, and `operator_tx_gate:true`
when send capability is present. The validator rejects unsupported capabilities,
invalid IDs, duplicate capabilities, and inconsistent ownership declarations.
A canonical SHA-256 digest is computed over sorted compact JSON.

## 3. Normalized event envelope

Required fields: `event_id`, `node_id`, `channel_id`, `direction` (rx/tx/forward/receipt),
`observed_at` (ISO timestamp), `payload_bytes`, and `delivery_state`
(observed/queued/custody/delivered/failed/expired/rejected). The adapter identity,
gateway identity and transport are attached by the contract validator. Optional
fields include destination, channel label, preset, RSSI, SNR, hop count, message
kind and privacy class. Private/redacted payload previews are removed by the
collector.

Delivery states are deliberately distinct:
- queued: R-LINK accepted a local outbox item.
- custody: the native gateway accepted responsibility.
- delivered: an end-to-end delivery observation exists.
- failed/rejected/expired: terminal result with a reason.

## 4. Registration and revocation

All registry endpoints require the operator/member room bearer credential:

- `POST /api/v1/adapters/register` body: `{"manifest":{...}}`
- `GET /api/v1/adapters` lists active and revoked registrations.
- `POST /api/v1/adapters/{adapter_id}/revoke` disables the registration.

Registration is idempotent for the same adapter and manifest. An existing adapter
or gateway identity cannot be silently rebound to a different manifest. If a
gateway includes `adapter_id` in its inventory report, ingest verifies that the
registration is active and bound to the same gateway and transport. Registration
does not enable transmit, create memberships, or open public enrollment.

## 5. Gateway software

- Meshtastic: host service uses the Meshtastic Python client's SerialInterface or
  TCPInterface. It exposes node inventory, configured channel and sendText. Its
  receive event preview is redacted by default; publishing message text requires
  explicit privacy configuration.
- MeshCore: host service connects to a local authenticated MeshCore Companion
  bridge that delegates to the native MeshCore client. It supports channel
  datagrams only; no peer unicast is advertised. The bridge owns Companion/BLE/
  serial framing and link behavior.
- KISS/AX.25: KISS escaping and AX.25 UI/no-layer-3 encoding are implemented.
  RX is printable plaintext only. TX defaults off and requires a local callsign,
  allowlisted destination, explicit operator TX enable and local adapter token.
  No encrypted payloads or automatic cross-transport relay are allowed.

## 6. Routing and traffic intelligence

For a unicast destination, the collector considers only gateways advertising that
node and the exact channel with gateway, node and channel send permissions enabled.
It ranks recent route observations using smoothed delivery success, latency, hop
count and freshness. With no route history, a neutral prior is used. The selected
gateway receives the expiring outbox item; the gateway agent still rechecks its
native destination and channel policy. The decision is retained for audit.

Cross-transport routing is disabled by default. KISS/AX.25 is excluded from
cross-gateway relay as well as cross-transport routing. Enabling the general
cross-transport override does not override the KISS restriction.

`GET /api/v1/traffic/intelligence` reports observed per-transport/channel
traffic, preset counts, route candidate scores and age-qualified spectrum
observations. `GET /api/v1/routes/decisions` reports route choices. RSSI/SNR,
airtime and message density are historical observations, not a channel-clear
test, a regulatory determination or transmit authorization.

## 7. Venice LoRa Room

The standalone room serves a private node directory, gateway/channel inventory,
channel subscriptions, SSE live events, authorized message submission, route
history, preset/channel rankings and spectrum observations. Channel subscription
credentials expire after one hour. Public views are aggregate-only; detailed
directory and subscription access require the room token. The present token is a
shared operator/member credential, not a multi-user identity or per-member ACL.
A channel subscription is receive-only; sending goes through the separate
authorized outbox and native gateway agent.

## 8. Verification limits

CI can validate the manifest, registry, route selection, KISS/AX.25 codec, local
HTTP gateway behavior and Docker collector. It cannot prove RF operation,
regional compliance, antenna performance, BLE pairing, actual MeshCore
Companion API compatibility, or remote delivery over live radios. Those remain
deployment-specific and are not represented as passed tests.
