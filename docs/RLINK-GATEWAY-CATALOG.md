# R-LINK Application Gateway Service Catalog v0.1

This catalog defines useful gateway families beyond JSON serialization, Nostr events and LWeb endpoints. It is a proposal; service IDs and wire schemas must be allocated in the RP13 registry before interoperability is claimed.

| Service family | Example operation | Why it complements unified RP13 |
|---|---|---|
| Service discovery | `DISCOVER(service, version, scope)` | Find a local gateway, relay, cache, map or sensor service without hardcoding node addresses. |
| Capability query | `CAPS(node_or_service)` | Learn whether a peer supports blob transfer, compression profiles, transports or actions. |
| RPC / action dispatch | `INVOKE(service, action, args)` | Trigger authorized local actions using the existing Anycast/action model. |
| Presence / reachability | `PRESENCE(node, lease)` | Distinguish a known identity from a recently reachable node. |
| Telemetry / diagnostics | `METRIC(name, value, unit, time)` | Expose radio/link health, queue depth, battery and service health. |
| Content-addressed storage | `PUT(hash, manifest)`, `GET(hash)` | Share deduplicated files, audio, maps and documents with integrity checks. |
| Chunked transfer | `WANT(hash, ranges)`, `CHUNK(hash, offset, bytes)` | Resume interrupted transfers and avoid resending completed data. |
| Local event bus | `SUBSCRIBE(topic, filter)` | Bridge sensors, user actions and local applications without requiring internet. |
| Store-and-forward inbox | `ENQUEUE(recipient, expiry, priority)` | Deliver messages when a peer returns online. |
| Map / anchor service | `RESOLVE(anchor_id)` | Resolve compact spatial references to locally cached context. |
| Identity lifecycle | `ENROLL`, `ROTATE`, `REVOKE` | Coordinate trust changes while keeping credentials and policy enforcement local. |
| Time / status beacon | `TIME`, `STATUS` | Support expiring leases and coarse network health without a permanent internet clock. |
| Egress translator | `FETCH`, `PUBLISH`, `BRIDGE` | A permissioned gateway to HTTP, Nostr, email or other external systems. |

## Common gateway envelope

The gateway should normalize requests into a small internal envelope independent of JSON, CBOR or RP13E binary representation:

- `request_id`: deduplication/correlation identifier;
- `origin`: authenticated RP13 peer identity;
- `service_id` and `operation`;
- `schema_id` and `schema_version`;
- `deadline_or_expiry`;
- `priority` and bounded resource budget;
- `payload_ref` or bounded inline payload;
- `authorization_context`.

The wire representation is selected by the transport/application profile. JSON is suitable for human-facing APIs and browser integrations; compact binary is preferred over constrained radio links. Gateway translation treats untrusted JSON as input data and validates it before producing an RP13 action or transport payload.

## Existing Chirp Bridge overlap

The Chirp Bridge router already declares message kinds for Text, Pointer, Want, Blob, GPS, BlobChunk, Sync, Print, SOS, Wiki, MBTiles, Crypto, Telemetry, Bulletin, TTS, Auth and Game. R-LINK should map these into shared service families rather than inventing duplicate message taxonomies. The Chirp Bridge COBS framing and router remain a separate implementation until an explicit interoperability adapter is written.

## Security and resource rules

- Authenticate and authorize before executing a service operation.
- Apply per-origin rate limits and bounded payload / queue / chunk sizes.
- Bind service IDs to local handler schemas; never infer argument schema from untrusted payload bytes.
- Make operations idempotent where possible; otherwise require request IDs and replay protection.
- Separate radio/link acknowledgements from application delivery receipts.
- Egress is disabled unless explicitly enabled by local policy.
