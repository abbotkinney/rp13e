# R-LINK Stabilization v0.2

**Status:** implementation branch; CI run #305 passed on commit `5d3c5d3735b66898316f9570d7124e05f53736bf`. This milestone does not enable radio hardware, public transmission, or a public deployment.

## Product boundary

R-LINK is an independent system. Its core, adapter contract, native gateway services, collector, browser room and spectrum intelligence do not require RP13E, Venice Bridge, Chirp Bridge, Supabase or a hosted control plane to be operational. Those projects may provide optional integrations.

R-LINK does not implement a second radio MAC. The firmware or native stack attached to each physical radio retains channel access, framing, link ACK/retry, duplicate suppression and fragmentation where those capabilities are provided. R-LINK performs higher-level route/gateway selection, policy, message lifecycle and traffic intelligence.

## v0.2 remediation

- Strict event and observation field/type/range validation.
- Aggregate-only public snapshot and public-only redacted SSE events.
- Operator-protected detailed snapshot and inventory endpoints.
- Authenticated channel join with an expiring channel subscription credential and channel-filtered SSE.
- Complete gateway inventory reconciliation and expiry of stale node/channel inventory (default 300 seconds).
- Stable outbox message IDs derived from client nonce; conflicting nonce reuse is rejected.
- Delivery receipt state is monotonic; terminal states cannot be downgraded.
- Reticulum native send intent is persisted before native dispatch. Replays return the stored result rather than issuing another radio send. A crash after intent persistence but before final receipt is unresolved and requires reconciliation; this is deliberately safer than duplicate transmission.
- Dashboard measurement rendering treats gateway values as untrusted and escapes them before HTML insertion.
- Rust Clippy test-module ordering fix.

## Security and product limitations

- The current room credential is a shared operator/member bearer token, not a multi-user identity and role system.
- Public telemetry is aggregate-only; individual events require explicit public classification to appear in the public stream.
- Channel subscription credentials expire after one hour and are created only after room-token authorization.
- Native Meshtastic and MeshCore host BLE runtimes are still integration work; their Rust state machines do not by themselves constitute live gateway processes.
- KISS/AX.25 remains an authorized host/TNC integration boundary; amateur-radio rules and local operator configuration must be verified independently.
- Reticulum idempotency prevents blind duplicate sends after a persisted intent. It cannot atomically transact a database write with a radio/network side effect; unresolved sends must not be reported as delivered.
- No physical radio tests, spectrum scans, regulatory determinations, live gateways, public enrollment or public deployment are claimed.

## Acceptance evidence

CI run #305 passed: Rust tests, Clippy, table validation, Python compilation/tests, C99 header checks, Docker Compose configuration validation, Docker image build and container health/page/public-snapshot smoke tests. The follow-up documentation-only commit should retain this result; rerun CI after subsequent code changes.
