# LWeb Enrollment API 0.1 — experimental

This API implements one-time invitations and machine public-key registration.

Endpoints:
- GET /health: liveness.
- GET /api/status: aggregate counts only.
- POST /api/invitations: admin-only invitation creation. JSON: {"ttl_seconds":3600}. Requires Authorization: Bearer with LWEB_ADMIN_TOKEN.
- POST /api/enroll: consumes one invitation and registers an Ed25519 public key. JSON fields: invite_token, machine_name, ed25519_public_key (base64 32-byte key).
- POST /api/machines/{enrollment_id}/revoke: admin-only, permanently marks an enrolled identity revoked and appends an audit event. Optional JSON: {"reason":"lost_device"}. Repeated revocation is idempotent.

Invitation values are cryptographically random, returned once, and stored only as SHA-256 hashes. Redemption is expiry-checked and transactional, so each token can be used once. Duplicate public keys are rejected. Private keys are generated and retained by the enrolling machine; the server never creates or returns them. Responses use Cache-Control: no-store.

Local run:
    export LWEB_ADMIN_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
    export LWEB_ENROLLMENT_DB=/tmp/lweb-enrollment.sqlite3
    python lweb_enrollment.py

Deployment gates:
- HTTPS at public edge.
- LWEB_ADMIN_TOKEN set as a secret, at least 32 characters.
- Persistent disk mounted at /var/data, or migrate to managed PostgreSQL before multiple instances. SQLite on ephemeral storage is not durable.
- Distributed rate limiting, audit export, key rotation, signed manifests, and asymmetric peer authentication remain future work.
- Revocation is currently recorded in the enrollment registry only. The existing RP13E TCP runtime still uses its separate configured PSK trust list and does not consult this registry; this endpoint does **not** yet terminate or block an established/runtime peer. Do not describe a machine as operationally disconnected until the runtime handshake enforces this registry.
- Do not expose the experimental TCP daemon or unauthenticated runtime status publicly.
- lweb://join remains a URI namespace proposal; no OS URI handler is registered. Shareable invites are HTTPS URLs containing the one-time token.

Registration is not authorization. This service does not grant RPRL permissions, execute RPFS transitions, or authorize MCP tools.
