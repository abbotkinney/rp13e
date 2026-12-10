"""Shared SQLite/PostgreSQL persistence for LWeb enrollment and RP13E runtime.

DATABASE_URL selects PostgreSQL (psycopg 3); otherwise local SQLite is used.
PostgreSQL mode is shared by enrollment and all runtime nodes.
"""
from __future__ import annotations
import os
import sqlite3
from pathlib import Path

class _PostgresCompat:
    def __init__(self, conn): self._conn = conn
    def execute(self, sql, params=()):
        return self._conn.execute(sql.replace("BEGIN IMMEDIATE", "BEGIN").replace("?", "%s"), params)
    def commit(self): return self._conn.commit()
    def rollback(self): return self._conn.rollback()
    def close(self): return self._conn.close()
    def __enter__(self):
        # Do not enter psycopg's implicit transaction context: callers may issue
        # explicit BEGIN IMMEDIATE (translated to BEGIN) for atomic API writes.
        return self
    def __exit__(self, typ, value, tb):
        try:
            if typ is None: self._conn.commit()
            else: self._conn.rollback()
        finally:
            self._conn.close()
        return False
    def __getattr__(self, name): return getattr(self._conn, name)

def connect(sqlite_path=None):
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        try: import psycopg
        except ImportError as exc:
            raise RuntimeError("DATABASE_URL requires psycopg[binary]>=3.2") from exc
        conn = psycopg.connect(url, connect_timeout=5)
        # Keep all unqualified LWeb SQL inside the isolated, non-API schema.
        # The schema is provisioned separately; this connection does not create it.
        conn.execute("SET search_path TO lweb, public")
        return _PostgresCompat(conn)
    path = sqlite_path or os.environ.get("LWEB_ENROLLMENT_DB", "/var/data/lweb-enrollment.sqlite3")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    return db

def _execute_many(db, statements):
    for statement in statements: db.execute(statement)

def init_identity_schema(db):
    pg = bool(os.environ.get("DATABASE_URL", "").strip())
    if pg:
        # Serialize idempotent DDL when multiple runtime nodes boot together.
        db.execute("SELECT pg_advisory_xact_lock(1280723522)")
        statements = [
          """CREATE TABLE IF NOT EXISTS invitations(
            invite_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE,
            created_at BIGINT NOT NULL, expires_at BIGINT NOT NULL,
            redeemed_at BIGINT, enrollment_id TEXT)""",
          """CREATE TABLE IF NOT EXISTS machines(
            enrollment_id TEXT PRIMARY KEY, machine_name TEXT NOT NULL,
            public_key_b64 TEXT NOT NULL UNIQUE, key_fingerprint TEXT NOT NULL UNIQUE,
            enrolled_at BIGINT NOT NULL, invite_id TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL CHECK(status IN ('active','revoked')),
            node_id BIGINT UNIQUE,
            FOREIGN KEY(invite_id) REFERENCES invitations(invite_id))""",
          "ALTER TABLE machines ADD COLUMN IF NOT EXISTS node_id BIGINT",
          "CREATE UNIQUE INDEX IF NOT EXISTS machines_node_id ON machines(node_id)",
          """CREATE TABLE IF NOT EXISTS revocation_events(
            event_id TEXT PRIMARY KEY, enrollment_id TEXT NOT NULL,
            action TEXT NOT NULL CHECK(action='revoked'),
            occurred_at BIGINT NOT NULL, reason TEXT NOT NULL,
            FOREIGN KEY(enrollment_id) REFERENCES machines(enrollment_id))""",
          "CREATE INDEX IF NOT EXISTS invitations_expiry ON invitations(expires_at)",
        ]
        _execute_many(db, statements)
        return
    statements = [
      """CREATE TABLE IF NOT EXISTS invitations(
        invite_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE,
        created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL,
        redeemed_at INTEGER, enrollment_id TEXT)""",
      """CREATE TABLE IF NOT EXISTS machines(
        enrollment_id TEXT PRIMARY KEY, machine_name TEXT NOT NULL,
        public_key_b64 TEXT NOT NULL UNIQUE, key_fingerprint TEXT NOT NULL UNIQUE,
        enrolled_at INTEGER NOT NULL, invite_id TEXT NOT NULL UNIQUE,
        status TEXT NOT NULL CHECK(status IN ('active','revoked')),
        node_id INTEGER UNIQUE,
        FOREIGN KEY(invite_id) REFERENCES invitations(invite_id))""",
    ]
    _execute_many(db, statements)
    columns = {row[1] for row in db.execute("PRAGMA table_info(machines)").fetchall()}
    if "node_id" not in columns: db.execute("ALTER TABLE machines ADD COLUMN node_id INTEGER")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS machines_node_id ON machines(node_id)")
    _execute_many(db, [
      "CREATE TABLE IF NOT EXISTS revocation_events(event_id TEXT PRIMARY KEY, enrollment_id TEXT NOT NULL, action TEXT NOT NULL CHECK(action='revoked'), occurred_at INTEGER NOT NULL, reason TEXT NOT NULL, FOREIGN KEY(enrollment_id) REFERENCES machines(enrollment_id))",
      "CREATE INDEX IF NOT EXISTS invitations_expiry ON invitations(expires_at)",
    ])

def init_runtime_schema(db):
    pg = bool(os.environ.get("DATABASE_URL", "").strip())
    if pg:
        # Same transaction-scoped lock as identity schema initialization.
        db.execute("SELECT pg_advisory_xact_lock(1280723522)")
        _execute_many(db, [
          """CREATE TABLE IF NOT EXISTS peer_state(
            receiver_id BIGINT NOT NULL, peer_id BIGINT NOT NULL,
            last_rx_counter BIGINT NOT NULL,
            PRIMARY KEY(receiver_id,peer_id))""",
          """CREATE TABLE IF NOT EXISTS event_log(
            id BIGSERIAL PRIMARY KEY, receiver_id BIGINT NOT NULL,
            received_at DOUBLE PRECISION NOT NULL, peer_id BIGINT NOT NULL,
            counter BIGINT NOT NULL, metric TEXT NOT NULL, value TEXT,
            unit TEXT NOT NULL, timestamp BIGINT NOT NULL, quality BIGINT NOT NULL,
            wire_hex TEXT NOT NULL)""",
          "ALTER TABLE peer_state ADD COLUMN IF NOT EXISTS receiver_id BIGINT NOT NULL DEFAULT 0",
          "ALTER TABLE peer_state DROP CONSTRAINT IF EXISTS peer_state_pkey",
          "CREATE UNIQUE INDEX IF NOT EXISTS peer_state_receiver_peer ON peer_state(receiver_id,peer_id)",
          "ALTER TABLE event_log ADD COLUMN IF NOT EXISTS receiver_id BIGINT NOT NULL DEFAULT 0",
          "ALTER TABLE event_log DROP CONSTRAINT IF EXISTS event_log_peer_id_counter_key",
          "CREATE UNIQUE INDEX IF NOT EXISTS event_log_receiver_peer_counter ON event_log(receiver_id,peer_id,counter)",
        ])
        return
    _execute_many(db, ["""CREATE TABLE IF NOT EXISTS peer_state(
        receiver_id INTEGER NOT NULL, peer_id INTEGER NOT NULL,
        last_rx_counter INTEGER NOT NULL, PRIMARY KEY(receiver_id,peer_id))"""])
    peer_cols = {row[1] for row in db.execute("PRAGMA table_info(peer_state)").fetchall()}
    if "receiver_id" not in peer_cols:
        db.execute("ALTER TABLE peer_state RENAME TO peer_state_legacy")
        db.execute("""CREATE TABLE peer_state(receiver_id INTEGER NOT NULL,
            peer_id INTEGER NOT NULL,last_rx_counter INTEGER NOT NULL,
            PRIMARY KEY(receiver_id,peer_id))""")
        db.execute("INSERT INTO peer_state(receiver_id,peer_id,last_rx_counter) SELECT 0,peer_id,last_rx_counter FROM peer_state_legacy")
        db.execute("DROP TABLE peer_state_legacy")
    _execute_many(db, ["""CREATE TABLE IF NOT EXISTS event_log(
        id INTEGER PRIMARY KEY AUTOINCREMENT, receiver_id INTEGER NOT NULL,
        received_at REAL NOT NULL, peer_id INTEGER NOT NULL, counter INTEGER NOT NULL,
        metric TEXT NOT NULL, value TEXT, unit TEXT NOT NULL,
        timestamp INTEGER NOT NULL, quality INTEGER NOT NULL, wire_hex TEXT NOT NULL)"""])
    event_cols = {row[1] for row in db.execute("PRAGMA table_info(event_log)").fetchall()}
    if "receiver_id" not in event_cols:
        db.execute("ALTER TABLE event_log RENAME TO event_log_legacy")
        db.execute("""CREATE TABLE event_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT, receiver_id INTEGER NOT NULL,
            received_at REAL NOT NULL, peer_id INTEGER NOT NULL, counter INTEGER NOT NULL,
            metric TEXT NOT NULL, value TEXT, unit TEXT NOT NULL,
            timestamp INTEGER NOT NULL, quality INTEGER NOT NULL, wire_hex TEXT NOT NULL)""")
        db.execute("""INSERT INTO event_log(id,receiver_id,received_at,peer_id,counter,metric,value,unit,timestamp,quality,wire_hex)
            SELECT id,0,received_at,peer_id,counter,metric,value,unit,timestamp,quality,wire_hex FROM event_log_legacy""")
        db.execute("DROP TABLE event_log_legacy")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS peer_state_receiver_peer ON peer_state(receiver_id,peer_id)")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS event_log_receiver_peer_counter ON event_log(receiver_id,peer_id,counter)")
