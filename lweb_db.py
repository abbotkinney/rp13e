"""Shared SQLite/PostgreSQL persistence for LWeb enrollment and RP13E runtime.

DATABASE_URL selects PostgreSQL (psycopg 3); otherwise local SQLite is used.
The PostgreSQL mode is intended for durable shared identity/revocation state.
"""
from __future__ import annotations
import os
import sqlite3
from pathlib import Path

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

class _PostgresCompat:
    def __init__(self, conn):
        self._conn = conn
    def execute(self, sql, params=()):
        sql = sql.replace("BEGIN IMMEDIATE", "BEGIN")
        sql = sql.replace("?", "%s")
        return self._conn.execute(sql, params)
    def commit(self): return self._conn.commit()
    def rollback(self): return self._conn.rollback()
    def close(self): return self._conn.close()
    def __enter__(self):
        self._conn.__enter__()
        return self
    def __exit__(self, typ, value, tb):
        return self._conn.__exit__(typ, value, tb)
    def __getattr__(self, name): return getattr(self._conn, name)

def connect(sqlite_path=None):
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        try:
            import psycopg
        except ImportError as exc:
            raise RuntimeError("DATABASE_URL requires psycopg[binary]>=3.2") from exc
        return _PostgresCompat(psycopg.connect(url, connect_timeout=5))
    path = sqlite_path or os.environ.get("LWEB_ENROLLMENT_DB", "/var/data/lweb-enrollment.sqlite3")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    return db

def _execute_many(db, statements):
    for statement in statements:
        db.execute(statement)

def init_identity_schema(db):
    pg = bool(os.environ.get("DATABASE_URL", "").strip())
    if pg:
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
    else:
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
          "CREATE TABLE IF NOT EXISTS revocation_events(event_id TEXT PRIMARY KEY, enrollment_id TEXT NOT NULL, action TEXT NOT NULL CHECK(action='revoked'), occurred_at INTEGER NOT NULL, reason TEXT NOT NULL, FOREIGN KEY(enrollment_id) REFERENCES machines(enrollment_id))",
          "CREATE INDEX IF NOT EXISTS invitations_expiry ON invitations(expires_at)",
        ]
        _execute_many(db, statements[:2])
        columns = {row[1] for row in db.execute("PRAGMA table_info(machines)").fetchall()}
        if "node_id" not in columns:
            db.execute("ALTER TABLE machines ADD COLUMN node_id INTEGER")
        _execute_many(db, statements[2:])
        db.execute("CREATE UNIQUE INDEX IF NOT EXISTS machines_node_id ON machines(node_id)")
        return
    _execute_many(db, statements)

def init_runtime_schema(db):
    pg = bool(os.environ.get("DATABASE_URL", "").strip())
    if pg:
        statements = [
          """CREATE TABLE IF NOT EXISTS peer_state(
            peer_id BIGINT PRIMARY KEY, last_rx_counter BIGINT NOT NULL)""",
          """CREATE TABLE IF NOT EXISTS event_log(
            id BIGSERIAL PRIMARY KEY, received_at DOUBLE PRECISION NOT NULL,
            peer_id BIGINT NOT NULL, counter BIGINT NOT NULL,
            metric TEXT NOT NULL, value TEXT, unit TEXT NOT NULL,
            timestamp BIGINT NOT NULL, quality BIGINT NOT NULL,
            wire_hex TEXT NOT NULL, UNIQUE(peer_id,counter))""",
        ]
    else:
        statements = [
          """CREATE TABLE IF NOT EXISTS peer_state(
            peer_id INTEGER PRIMARY KEY, last_rx_counter INTEGER NOT NULL)""",
          """CREATE TABLE IF NOT EXISTS event_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT, received_at REAL NOT NULL,
            peer_id INTEGER NOT NULL, counter INTEGER NOT NULL,
            metric TEXT NOT NULL, value TEXT, unit TEXT NOT NULL,
            timestamp INTEGER NOT NULL, quality INTEGER NOT NULL,
            wire_hex TEXT NOT NULL, UNIQUE(peer_id,counter))""",
        ]
    _execute_many(db, statements)
