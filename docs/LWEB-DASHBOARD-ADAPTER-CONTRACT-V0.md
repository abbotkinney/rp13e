# LWeb dashboard adapter contract (draft v0)

Status: design boundary only. This is not a finalized LWeb schema and is not wired into the LWeb runtime.

## Goal
Host the RP-13E/Venice Mesh dashboard inside a future LWeb environment without coupling the UI to Android USB APIs, desktop serial APIs, or a particular LWeb transport.

## Separation of responsibilities
- Radio adapter owns the physical Meshtastic connection (Android USB host, desktop serial, or future gateway).
- Protocol adapter decodes Meshtastic events and invokes RP13E validation. Authentication and replay decisions remain adapter-side, never trusted to browser UI.
- Dashboard API exposes normalized, read-only status and event data.
- Presentation consumes the API. LWeb may host the static presentation and proxy/bridge API calls later.

## Draft API namespace
/api/rp13e/v1

### GET /api/rp13e/v1/health
    {"schema":"rp13e.dashboard.health.v1","ok":true}

### GET /api/rp13e/v1/status
    {"schema":"rp13e.dashboard.status.v1","mode":"read-only","transport":{"kind":"meshtastic","state":"connected"},"device":{"family":"seeed-xiao-esp32s3-wio-sx1262","usb_attached":true},"counts":{"nodes":0,"rx_packets":0,"rp13e_accepted":0,"rp13e_rejected":0},"security":{"provisioned_peer_count":0,"replay_state":"volatile"},"updated_at":"2026-12-09T00:00:00Z"}

### GET /api/rp13e/v1/nodes
    {"schema":"rp13e.dashboard.nodes.v1","items":[]}

### GET /api/rp13e/v1/events?limit=50
    {"schema":"rp13e.dashboard.events.v1","items":[]}

## Compatibility rules
1. JSON UTF-8; timestamps are RFC 3339 UTC.
2. Additive optional fields are allowed within v1. Never silently change field meaning or units.
3. Breaking changes require a new major API version and schema identifier.
4. Unknown fields must be ignored by clients.
5. UI tolerates unavailable transport, missing optional telemetry, and empty node/event lists.
6. All dashboard endpoints are read-only. No radio transmit/configuration endpoints are defined.
7. Never expose PSKs, enrollment secrets, device credentials, or raw provisioning files.
8. A gateway may proxy this API from LWeb, but browser clients must not gain direct serial/USB access.

## LWeb integration gates
Before implementation, define LWeb route registration, static asset packaging, authentication/session model, origin/CORS policy, capability permissions, request/response envelope, and offline asset-loading behavior. Then implement an adapter mapping LWeb-native handlers to these stable response schemas. Keep LWeb-specific code in a separate adapter module.

This proposal preserves portability. It does not claim the LWeb schema or runtime is known, finalized, or implemented.
