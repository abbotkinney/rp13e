# LWeb Enrollment API 0.1 — experimental

This API implements one-time invitations and machine public-key registration. Shared persistence supports local SQLite and PostgreSQL for hosted identity and revocation.

Endpoints:
- GET /health: liveness.
- GET /api/status: aggregate counts only.
- POST /api/invitations: admin-only invitation creation. JSON: {"ttl_seconds":3600}. Requires Authorization: Bearer with LWEB_ADMIN_TOKEN.
- POST /api/enroll: consumes one invitation and registers an Ed25519 public key plus a unique RP13E node ID. JSON fields: invite_token, machine_name, ed25519_public_key (base64 32-byte key), node_id (RP13E unicast 1..0xFEFF).
- POST /api/machines/{enrollment_id}/revoke: admin-only, permanently marks an enrolled identity revoked and appends an audit event. Optional JSON: {"reason":"lost_device"}. Repeated revocation is idempotent.

Invitation values are cryptographically random, returned once, and stored only as SHA-256 hashes. Redemption is expiry-checked and transactional, so each token can be used once. Duplicate public keys are rejected. Private keys are generated and retained by the enrolling machine; the server never creates or returns them. Responses use Cache-Control: no-store.

PostgreSQL mode: install psycopg[binary]>=3.2,<4 and set DATABASE_URL to the same PostgreSQL database used by every runtime node. Hosted URLs must use sslmode=require. Invitation, machine identity, revocation audit, replay counters, and accepted telemetry events share this database. SQLite remains the local fallback when DATABASE_URL is unset.

Enrollment safety gate: LWEB_ENROLLMENT_ENABLED defaults to false. Both invitation creation and redemption return HTTP 503 while disabled. Enable only after durable PostgreSQL, database TLS, public HTTPS, admin-secret storage, rate limiting, and monitoring are verified.

Local run:
    export LWEB_ADMIN_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
    export LWEB_ENROLLMENT_DB=/tmp/lweb-enrollment.sqlite3
    python lweb_enrollment.py

Deployment gates:
- HTTPS at public edge.
- LWEB_ADMIN_TOKEN set as a secret, at least 32 characters.
- Shared managed PostgreSQL with backups and TLS. SQLite is local development only; do not deploy it on ephemeral storage.
- Distributed rate limiting, audit export, key rotation, signed manifests, and asymmetric peer authentication remain future work.
- Runtime handshake enforcement now checks the shared machine node_id registry for active status before issuing a challenge. Revocation blocks subsequent handshakes for every runtime using the same DATABASE_URL; it does not terminate an already-established TCP session. The registered Ed25519 public key is stored and fingerprinted but is not yet used for challenge signatures; the handshake still requires the separately provisioned PSK.
- Do not expose the experimental TCP daemon or unauthenticated runtime status publicly.
- lweb://join remains a URI namespace proposal; no OS URI handler is registered. Shareable invites are HTTPS URLs containing the one-time token.

Registration is not authorization. This service does not grant RPRL permissions, execute RPFS transitions, or authorize MCP tools.
