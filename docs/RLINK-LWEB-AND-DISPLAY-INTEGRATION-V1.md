# R-LINK LWeb and Node Display Integration v1

**Status:** architecture contract; no display hardware validation claimed.

## 1. Who implements the envelope?

- R-LINK Core owns the canonical logical envelope, deterministic mapping, registry IDs, codecs, compatibility adapters and golden vectors.
- Every R-LINK-capable node implements only the small codec/profile subset required for its assigned role and transports. A node does not need CBOR or the full semantic registry if it only forwards an already authenticated opaque frame.
- RP13 v1 remains its own 13-byte legacy codec. It does not acquire RP13E authentication or R-LINK policy implicitly.
- RP13E implements the authenticated profile and security/admission boundary for capable endpoints. Existing experimental x256 remains explicitly experimental.
- Transport gateways translate between transport framing and the R-LINK logical envelope; they preserve the original application frame and do not become a second MAC.
- LWeb consumes R-LINK APIs/events and presents identity, qualification, capability and node status. LWeb should not independently reimplement radio packet encoding, assign node trust from UI state, or hold fleet-wide shared secrets.

## 2. Suggested LWeb contract

LWeb should consume versioned API objects/events for:
- node.advertisement.received
- node.enrollment.requested
- node.identity.verified
- node.interview.started
- node.capability.updated
- node.qualification.completed
- node.grant.issued
- node.grant.revoked
- node.telemetry.updated

Each event carries schema version, candidate ID/key fingerprint, evidence reference, timestamp, status and scope as appropriate. Sensitive key material and raw credentials are never exposed to the browser. LWeb can use deterministic CBOR or JSON over HTTPS/WSS at the application boundary; this does not change the RP13 radio frame.

The current abbotkinney/lweb repository is effectively a placeholder (README only). Treat this as an integration contract, not a claim that LWeb already has these APIs.

## 3. Node displays

Displays are optional peripherals and must not be dependencies of R-LINK Core.

### E-ink
Use for slowly changing, persistent information: short node ID/pseudonymous label, role and qualification tier, last-known transport/status, grant expiry or QUARANTINED state, and a QR code containing a public enrollment URL/token request only, never a secret.

Refresh on state change or a bounded interval. Display stale-data age. Do not show private key material, session keys, personal identity or sensitive neighbor lists.

### LED matrix
Use for fast local operational indication: heartbeat, transmit/receive activity, queue pressure, link/route warning, enrollment pending/denied, and authentication failure indication without leaking details.

LED patterns are informational, not authorization controls. A green LED must never itself mean that a remote peer is trusted.

## 4. Hardware-independent interface

The core emits typed status events. A display driver subscribes and renders them. The driver interface should expose init, render_identity, render_qualification, render_link_state, render_alert, sleep and health. It must tolerate a missing display, low battery, partial refresh and driver failure without affecting routing or security.

Hardware-specific drivers belong in RP13E firmware/platform integration, not in the shared envelope codec. A software mock can test event mapping and state rendering. Physical display, radio and power tests remain separate and are not claimed here.

## 5. Data minimization

The badge/LED output is a local status surface. It is not a public directory. Do not broadcast full node IDs, precise location, neighbor tables, personal data, key epochs or sensitive operational metrics unless local policy explicitly permits it.
