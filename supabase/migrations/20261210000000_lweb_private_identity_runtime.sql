-- LWeb identity/runtime storage: private schema, never exposed through PostgREST.
-- Apply using a privileged database connection. Application clients must not use
-- anon/authenticated keys to access these records.
BEGIN;

REVOKE ALL ON FUNCTION public.rls_auto_enable() FROM PUBLIC;
REVOKE ALL ON FUNCTION public.rls_auto_enable() FROM anon;
REVOKE ALL ON FUNCTION public.rls_auto_enable() FROM authenticated;
REVOKE ALL ON FUNCTION public.rls_auto_enable() FROM service_role;

CREATE SCHEMA IF NOT EXISTS lweb AUTHORIZATION postgres;
REVOKE ALL ON SCHEMA lweb FROM PUBLIC;
REVOKE ALL ON SCHEMA lweb FROM anon, authenticated, service_role;

CREATE TABLE IF NOT EXISTS lweb.invitations (
  invite_id TEXT PRIMARY KEY,
  token_hash TEXT NOT NULL UNIQUE,
  created_at BIGINT NOT NULL,
  expires_at BIGINT NOT NULL,
  redeemed_at BIGINT,
  enrollment_id TEXT
);
CREATE TABLE IF NOT EXISTS lweb.machines (
  enrollment_id TEXT PRIMARY KEY,
  machine_name TEXT NOT NULL,
  public_key_b64 TEXT NOT NULL UNIQUE,
  key_fingerprint TEXT NOT NULL UNIQUE,
  enrolled_at BIGINT NOT NULL,
  invite_id TEXT NOT NULL UNIQUE REFERENCES lweb.invitations(invite_id),
  status TEXT NOT NULL CHECK (status IN ('active','revoked')),
  node_id BIGINT UNIQUE
);
CREATE TABLE IF NOT EXISTS lweb.revocation_events (
  event_id TEXT PRIMARY KEY,
  enrollment_id TEXT NOT NULL REFERENCES lweb.machines(enrollment_id),
  action TEXT NOT NULL CHECK (action = 'revoked'),
  occurred_at BIGINT NOT NULL,
  reason TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS invitations_expiry ON lweb.invitations(expires_at);

CREATE TABLE IF NOT EXISTS lweb.peer_state (
  receiver_id BIGINT NOT NULL,
  peer_id BIGINT NOT NULL,
  last_rx_counter BIGINT NOT NULL,
  PRIMARY KEY (receiver_id, peer_id)
);
CREATE TABLE IF NOT EXISTS lweb.event_log (
  id BIGSERIAL PRIMARY KEY,
  receiver_id BIGINT NOT NULL,
  received_at DOUBLE PRECISION NOT NULL,
  peer_id BIGINT NOT NULL,
  counter BIGINT NOT NULL,
  metric TEXT NOT NULL,
  value TEXT,
  unit TEXT NOT NULL,
  timestamp BIGINT NOT NULL,
  quality BIGINT NOT NULL,
  wire_hex TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS peer_state_receiver_peer
  ON lweb.peer_state(receiver_id, peer_id);
CREATE UNIQUE INDEX IF NOT EXISTS event_log_receiver_peer_counter
  ON lweb.event_log(receiver_id, peer_id, counter);

ALTER TABLE lweb.invitations ENABLE ROW LEVEL SECURITY;
ALTER TABLE lweb.machines ENABLE ROW LEVEL SECURITY;
ALTER TABLE lweb.revocation_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE lweb.peer_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE lweb.event_log ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON ALL TABLES IN SCHEMA lweb FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA lweb FROM PUBLIC, anon, authenticated, service_role;

COMMIT;
