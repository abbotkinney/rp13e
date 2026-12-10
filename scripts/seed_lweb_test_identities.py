"""Seed deterministic, explicitly non-production identities for the Docker demo."""
import base64
import hashlib
import time
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lweb_db import connect, init_identity_schema

def seed(node_id):
    invite_id = "docker-demo-invite-%d" % node_id
    enrollment_id = "docker-demo-enrollment-%d" % node_id
    raw = bytes((node_id + i) % 256 for i in range(32))
    now = int(time.time())
    with connect() as db:
        init_identity_schema(db)
        db.execute("""INSERT INTO invitations(invite_id,token_hash,created_at,expires_at)
            VALUES(?,?,?,?) ON CONFLICT(invite_id) DO NOTHING""",
            (invite_id, hashlib.sha256(invite_id.encode()).hexdigest(), now, now + 86400))
        db.execute("""INSERT INTO machines
            (enrollment_id,machine_name,public_key_b64,key_fingerprint,enrolled_at,invite_id,status,node_id)
            VALUES(?,?,?,?,?,?, 'active',?)
            ON CONFLICT(node_id) DO UPDATE SET status='active'""",
            (enrollment_id, "docker-demo-node-%d" % node_id,
             base64.b64encode(raw).decode(), hashlib.sha256(raw).hexdigest(),
             now, invite_id, node_id))
    print("seeded test identity node_id=%d" % node_id)

if __name__ == "__main__":
    seed(1001)
    seed(1002)
