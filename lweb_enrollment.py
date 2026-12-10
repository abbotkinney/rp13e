"""LWeb one-time invitation and machine enrollment API (experimental, stdlib only)."""
from __future__ import annotations
import base64, hashlib, hmac, json, os, secrets, sqlite3, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

DB_PATH=os.environ.get("LWEB_ENROLLMENT_DB","/var/data/lweb-enrollment.sqlite3")
ADMIN_TOKEN=os.environ.get("LWEB_ADMIN_TOKEN","")
MAX_BODY=16384
MAX_TTL=86400
DEFAULT_TTL=3600

def connect():
    Path(DB_PATH).parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB_PATH,timeout=10)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA foreign_keys=ON")
    return db

def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS invitations(
          invite_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE,
          created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL,
          redeemed_at INTEGER, enrollment_id TEXT);
        CREATE TABLE IF NOT EXISTS machines(
          enrollment_id TEXT PRIMARY KEY, machine_name TEXT NOT NULL,
          public_key_b64 TEXT NOT NULL UNIQUE, key_fingerprint TEXT NOT NULL UNIQUE,
          enrolled_at INTEGER NOT NULL, invite_id TEXT NOT NULL UNIQUE,
          status TEXT NOT NULL CHECK(status IN ('active','revoked')),
          FOREIGN KEY(invite_id) REFERENCES invitations(invite_id));
        CREATE INDEX IF NOT EXISTS invitations_expiry ON invitations(expires_at);
        CREATE TABLE IF NOT EXISTS revocation_events(
          event_id TEXT PRIMARY KEY, enrollment_id TEXT NOT NULL,
          action TEXT NOT NULL CHECK(action='revoked'),
          occurred_at INTEGER NOT NULL, reason TEXT NOT NULL,
          FOREIGN KEY(enrollment_id) REFERENCES machines(enrollment_id));
        """)
init_db()

class Handler(BaseHTTPRequestHandler):
    server_version="LWebEnrollment/0.1"
    def log_message(self,fmt,*args):
        # Never log request bodies, invitation tokens, or Authorization headers.
        super().log_message(fmt,*args)
    def send_json(self,status,obj):
        payload=json.dumps(obj,separators=(",",":"),sort_keys=True).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(payload)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'none'; frame-ancestors 'none'")
        self.send_header("Strict-Transport-Security","max-age=31536000; includeSubDomains")
        self.end_headers()
        self.wfile.write(payload)
    def read_body(self):
        length=self.headers.get("Content-Length","")
        if not length.isdigit() or int(length)>MAX_BODY: raise ValueError()
        raw=self.rfile.read(int(length))
        if len(raw)!=int(length): raise ValueError()
        value=json.loads(raw.decode())
        if not isinstance(value,dict): raise ValueError()
        return value
    def authorized(self):
        if len(ADMIN_TOKEN)<32: return False
        expected=("Bearer "+ADMIN_TOKEN).encode()
        return hmac.compare_digest(self.headers.get("Authorization","").encode(),expected)
    def do_GET(self):
        path=urlparse(self.path).path
        if path=="/health":
            self.send_json(200,{"ok":True,"service":"lweb-enrollment/0.1"})
        elif path=="/api/status":
            with connect() as db:
                active=db.execute("SELECT COUNT(*) FROM machines WHERE status='active'").fetchone()[0]
                revoked=db.execute("SELECT COUNT(*) FROM machines WHERE status='revoked'").fetchone()[0]
                pending=db.execute("SELECT COUNT(*) FROM invitations WHERE redeemed_at IS NULL AND expires_at>?",(int(time.time()),)).fetchone()[0]
            self.send_json(200,{"service":"lweb-enrollment/0.1","active_machines":active,"revoked_machines":revoked,"pending_invitations":pending,"enrollment_open":False})
        elif path.startswith("/api/machines/") and path.endswith("/revoke"):
            if not self.authorized():
                self.send_json(401,{"error":"unauthorized"}); return
            enrollment_id=path[len("/api/machines/"):-len("/revoke")].strip("/")
            if not enrollment_id or "/" in enrollment_id:
                self.send_json(404,{"error":"not_found"}); return
            reason=data.get("reason","operator_revoked")
            if not isinstance(reason,str) or len(reason)>200 or any(ord(c)<32 for c in reason):
                self.send_json(400,{"error":"invalid_reason"}); return
            now=int(time.time())
            with connect() as db:
                db.execute("BEGIN IMMEDIATE")
                row=db.execute("SELECT status FROM machines WHERE enrollment_id=?",(enrollment_id,)).fetchone()
                if row is None:
                    db.rollback(); self.send_json(404,{"error":"machine_not_found"}); return
                if row[0]=="revoked":
                    db.commit(); self.send_json(200,{"enrollment_id":enrollment_id,"status":"revoked","changed":False}); return
                db.execute("UPDATE machines SET status='revoked' WHERE enrollment_id=?",(enrollment_id,))
                db.execute("INSERT INTO revocation_events(event_id,enrollment_id,action,occurred_at,reason) VALUES(?,?,?,?,?)",
                    (secrets.token_urlsafe(12),enrollment_id,"revoked",now,reason or "operator_revoked"))
                db.commit()
            self.send_json(200,{"enrollment_id":enrollment_id,"status":"revoked","changed":True,"revoked_at":now})
        elif path.startswith("/api/machines/") and path.endswith("/revoke"):
            if not self.authorized():
                self.send_json(401,{"error":"unauthorized"}); return
            enrollment_id=path[len("/api/machines/"):-len("/revoke")].strip("/")
            if not enrollment_id or "/" in enrollment_id:
                self.send_json(404,{"error":"not_found"}); return
            reason=data.get("reason","operator_revoked")
            if not isinstance(reason,str) or len(reason)>200 or any(ord(c)<32 for c in reason):
                self.send_json(400,{"error":"invalid_reason"}); return
            now=int(time.time())
            with connect() as db:
                db.execute("BEGIN IMMEDIATE")
                row=db.execute("SELECT status FROM machines WHERE enrollment_id=?",(enrollment_id,)).fetchone()
                if row is None:
                    db.rollback(); self.send_json(404,{"error":"machine_not_found"}); return
                if row[0]=="revoked":
                    db.commit(); self.send_json(200,{"enrollment_id":enrollment_id,"status":"revoked","changed":False}); return
                db.execute("UPDATE machines SET status='revoked' WHERE enrollment_id=?",(enrollment_id,))
                db.execute("INSERT INTO revocation_events(event_id,enrollment_id,action,occurred_at,reason) VALUES(?,?,?,?,?)",
                    (secrets.token_urlsafe(12),enrollment_id,"revoked",now,reason or "operator_revoked"))
                db.commit()
            self.send_json(200,{"enrollment_id":enrollment_id,"status":"revoked","changed":True,"revoked_at":now})
        else: self.send_json(404,{"error":"not_found"})
    def do_POST(self):
        path=urlparse(self.path).path
        try: data=self.read_body()
        except Exception:
            self.send_json(400,{"error":"invalid_request"}); return
        if path=="/api/invitations":
            if not self.authorized():
                self.send_json(401,{"error":"unauthorized"}); return
            ttl=data.get("ttl_seconds",DEFAULT_TTL)
            if type(ttl) is not int or not 60<=ttl<=MAX_TTL:
                self.send_json(400,{"error":"ttl_seconds must be an integer from 60 to 86400"}); return
            token=secrets.token_urlsafe(32); invite_id=secrets.token_urlsafe(12); now=int(time.time())
            with connect() as db:
                db.execute("INSERT INTO invitations(invite_id,token_hash,created_at,expires_at) VALUES(?,?,?,?)",
                    (invite_id,hashlib.sha256(token.encode()).hexdigest(),now,now+ttl))
            self.send_json(201,{"invite_id":invite_id,"invite_token":token,"expires_at":now+ttl,"redeem_endpoint":"/api/enroll"})
        elif path=="/api/enroll":
            token=data.get("invite_token"); name=data.get("machine_name"); pub=data.get("ed25519_public_key")
            if not isinstance(token,str) or not 20<=len(token)<=200:
                self.send_json(400,{"error":"invalid_invitation"}); return
            if not isinstance(name,str) or not 1<=len(name.strip())<=80 or any(ord(c)<32 for c in name):
                self.send_json(400,{"error":"invalid_machine_name"}); return
            if not isinstance(pub,str) or len(pub)>128:
                self.send_json(400,{"error":"invalid_public_key"}); return
            try: raw=base64.b64decode(pub,validate=True)
            except Exception:
                self.send_json(400,{"error":"invalid_public_key"}); return
            if len(raw)!=32:
                self.send_json(400,{"error":"ed25519_public_key_must_be_32_bytes"}); return
            fingerprint=hashlib.sha256(raw).hexdigest()
            token_hash=hashlib.sha256(token.encode()).hexdigest()
            now=int(time.time()); enrollment_id=secrets.token_urlsafe(18)
            try:
                with connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    row=db.execute("SELECT invite_id,expires_at,redeemed_at FROM invitations WHERE token_hash=?",(token_hash,)).fetchone()
                    if not row or row[1]<=now or row[2] is not None:
                        db.rollback(); self.send_json(401,{"error":"invalid_or_expired_invitation"}); return
                    db.execute("""INSERT INTO machines
                      (enrollment_id,machine_name,public_key_b64,key_fingerprint,enrolled_at,invite_id,status)
                      VALUES(?,?,?,?,?,?, 'active')""",(enrollment_id,name.strip(),pub,fingerprint,now,row[0]))
                    db.execute("UPDATE invitations SET redeemed_at=?,enrollment_id=? WHERE invite_id=?",(now,enrollment_id,row[0]))
                    db.commit()
            except sqlite3.IntegrityError:
                self.send_json(409,{"error":"machine_key_already_enrolled"}); return
            self.send_json(201,{"enrolled":True,"enrollment_id":enrollment_id,"machine_name":name.strip(),
                "key_fingerprint_sha256":fingerprint,"status":"active","next_step":"retain enrollment_id; private key remains on the machine"})
        else: self.send_json(404,{"error":"not_found"})

def main():
    if len(ADMIN_TOKEN)<32: raise SystemExit("LWEB_ADMIN_TOKEN must be at least 32 characters")
    ThreadingHTTPServer((os.environ.get("HOST","0.0.0.0"),int(os.environ.get("PORT","10000"))),Handler).serve_forever()
if __name__=="__main__": main()
