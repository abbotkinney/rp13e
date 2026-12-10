"""Experimental RP13E machine runtime: authenticated TCP frames + LWeb status API.

This is a deployable development runtime, not a production security certification.
Use private networks/VPN or add TLS termination before exposing it to the Internet.
"""
from __future__ import annotations
import argparse
import json
import os
import secrets
import socketserver
import sqlite3
import threading
import time
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from lweb_db import connect as open_db, init_identity_schema, init_runtime_schema

from rp13e_telemetry import MetricDefinition
from rp13e_two_machine import (
    MachineProfile, TrustedPeer, compare_manifests, receive_metric,
    verify_challenge, dictionary_digest, dictionary_crc32,
)

DEFAULT_CONFIG = "machine.json"

def load_config(path: str):
    data = json.loads(Path(path).read_text())
    defs = tuple(MetricDefinition(**row) for row in data["dictionary"])
    local = MachineProfile(
        node_id=int(data["node_id"]), name=data["name"],
        table_hash=int(data["table_hash"]), key_epoch=int(data["key_epoch"]),
        context_selector=int(data["context_selector"]), definitions=defs)
    peer_data = data["peer"]
    peer_defs = tuple(MetricDefinition(**row) for row in peer_data.get("dictionary", data["dictionary"]))
    peer = MachineProfile(
        node_id=int(peer_data["node_id"]), name=peer_data["name"],
        table_hash=int(peer_data["table_hash"]), key_epoch=int(peer_data["key_epoch"]),
        context_selector=int(peer_data["context_selector"]), definitions=peer_defs)
    if peer.node_id == local.node_id:
        raise ValueError("local and peer node IDs must differ")
    key = bytes.fromhex(peer_data["psk_hex"])
    if len(key) != 32:
        raise ValueError("peer.psk_hex must decode to exactly 32 bytes")
    if dictionary_digest(local.definitions) != dictionary_digest(peer.definitions):
        raise ValueError("local and peer dictionaries must match for telemetry profile 0.1")
    if local.table_hash != peer.table_hash or local.context_selector != peer.context_selector:
        raise ValueError("table_hash and context_selector must match for profile 0.1")
    return data, local, TrustedPeer.provisioned(peer, key)

class Runtime:
    def __init__(self, config_path: str, db_path: str):
        self.config_path = config_path
        self.config, self.profile, self.peer = load_config(config_path)
        self.db_path = db_path
        self.started_at = time.time()
        self.lock = threading.RLock()
        self.last_received = None
        self.last_error = None
        self.frames_received = 0
        self.frames_rejected = 0
        self._init_db()
        self.peer.replay_state.last_rx_ctr = self._load_counter()
        self.session_epoch_s = int(self.config.get("session_epoch_s", 1800000000))

    def _connect_db(self):
        return open_db(self.db_path)

    def _init_db(self):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect_db() as db:
            init_identity_schema(db)
            init_runtime_schema(db)
            db.execute("""INSERT INTO peer_state(receiver_id,peer_id,last_rx_counter)
                VALUES(?,?,0) ON CONFLICT(receiver_id,peer_id) DO NOTHING""",
                (self.profile.node_id, self.peer.profile.node_id))

    def _load_counter(self):
        with self._connect_db() as db:
            row = db.execute("SELECT last_rx_counter FROM peer_state WHERE receiver_id=? AND peer_id=?",
                             (self.profile.node_id, self.peer.profile.node_id)).fetchone()
            return int(row[0]) if row else 0

    def accept_frame(self, manifest, wire_hex):
        wire = bytes.fromhex(wire_hex)
        with self.lock:
            record = receive_metric(self.profile, self.peer, manifest, wire,
                                    session_epoch_s=self.session_epoch_s)
            counter = int.from_bytes(wire[1:3], "big")
            # Persist the accepted counter and event in one durable transaction.
            with self._connect_db() as db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("UPDATE peer_state SET last_rx_counter=? WHERE receiver_id=? AND peer_id=?",
                           (counter, self.profile.node_id, self.peer.profile.node_id))
                db.execute("""INSERT INTO event_log
                    (receiver_id,received_at,peer_id,counter,metric,value,unit,timestamp,quality,wire_hex)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (self.profile.node_id, time.time(), record["sender_id"], counter, record["metric"],
                     record["value"], record["unit"], record["timestamp"],
                     record["quality"], wire_hex))
                db.commit()
            self.frames_received += 1
            self.last_received = record
            self.last_error = None
            return {"accepted": True, "counter": counter, "record": record}

    def status(self):
        with self.lock, self._connect_db() as db:
            count = db.execute("SELECT COUNT(*) FROM event_log WHERE receiver_id=?", (self.profile.node_id,)).fetchone()[0]
            identity = db.execute("SELECT status FROM machines WHERE node_id=?",
                                  (self.peer.profile.node_id,)).fetchone()
            peer_active = bool(identity and identity[0] == "active")
            return {
                "runtime": "rp13e-machine-runtime/0.1-experimental",
                "lweb_namespace": "lweb://mesh",
                "node": self.profile.manifest(),
                "peer": {"node_id": self.peer.profile.node_id,
                         "name": self.peer.profile.name,
                         "trusted": peer_active,
                         "identity_status": identity[0] if identity else "not_enrolled",
                         "last_rx_counter": self.peer.replay_state.last_rx_ctr},
                "uptime_s": round(time.time() - self.started_at, 3),
                "frames_received": self.frames_received,
                "frames_rejected": self.frames_rejected,
                "persisted_events": count,
                "last_received": self.last_received,
                "last_error": self.last_error,
                "security_note": "PSK-authenticated experimental envelope; TCP is not encrypted. Do not expose publicly without TLS/VPN."
            }

class TCPHandler(socketserver.StreamRequestHandler):
    def handle(self):
        runtime: Runtime = self.server.runtime
        try:
            hello = json.loads(self.rfile.readline().decode("utf-8"))
            if hello.get("type") != "hello" or not isinstance(hello.get("manifest"), dict):
                raise ValueError("expected hello with manifest")
            manifest = hello["manifest"]
            # Shared identity registry is authoritative for new handshakes.
            # Revocation therefore blocks reconnects on every runtime using DATABASE_URL.
            sender_node_id = manifest.get("node_id")
            with runtime._connect_db() as identity_db:
                identity = identity_db.execute(
                    "SELECT status FROM machines WHERE node_id=?", (sender_node_id,)).fetchone()
            if identity is None or identity[0] != "active":
                raise ValueError("sender identity is not enrolled and active")
            compatibility = compare_manifests(runtime.peer.profile, manifest)
            if not compatibility["compatible"]:
                raise ValueError("manifest mismatch: " + ",".join(compatibility["mismatches"]))
            if manifest.get("node_id") == runtime.profile.node_id:
                raise ValueError("self-connection rejected")
            challenge = secrets.token_bytes(32)
            self.wfile.write((json.dumps({"type":"challenge","challenge_hex":challenge.hex()})+"\n").encode())
            proof_msg = json.loads(self.rfile.readline().decode("utf-8"))
            if proof_msg.get("type") != "proof" or not verify_challenge(
                    runtime.peer.profile, runtime.peer.key, challenge,
                    str(proof_msg.get("proof_hex",""))):
                raise ValueError("challenge proof rejected")
            self.wfile.write((json.dumps({"type":"ready","node_id":runtime.profile.node_id})+"\n").encode())
            packet = json.loads(self.rfile.readline().decode("utf-8"))
            if packet.get("type") != "frame":
                raise ValueError("expected frame packet")
            result = runtime.accept_frame(manifest, packet["wire_hex"])
            self.wfile.write((json.dumps({"type":"ack",**result})+"\n").encode())
        except Exception as exc:
            runtime.frames_rejected += 1
            runtime.last_error = str(exc)
            try:
                self.wfile.write((json.dumps({"type":"reject","error":str(exc)})+"\n").encode())
            except Exception:
                pass

class ThreadedTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

def send_frame(host: str, port: int, profile: MachineProfile, key: bytes,
               metric_id: int, value: str, timestamp_offset_s: int, counter: int):
    from rp13e_two_machine import challenge_proof, encode_metric
    import socket
    with socket.create_connection((host,port),timeout=10) as sock:
        stream = sock.makefile("rwb")
        manifest = profile.manifest()
        stream.write((json.dumps({"type":"hello","manifest":manifest})+"\n").encode()); stream.flush()
        challenge_msg = json.loads(stream.readline().decode())
        if challenge_msg.get("type") != "challenge": raise RuntimeError(str(challenge_msg))
        challenge = bytes.fromhex(challenge_msg["challenge_hex"])
        proof = challenge_proof(profile,key,challenge)
        stream.write((json.dumps({"type":"proof","proof_hex":proof})+"\n").encode()); stream.flush()
        ready = json.loads(stream.readline().decode())
        if ready.get("type") != "ready": raise RuntimeError(str(ready))
        wire = encode_metric(profile,key,metric_id=metric_id,value=value,
                             timestamp_offset_s=timestamp_offset_s,counter=counter)
        stream.write((json.dumps({"type":"frame","wire_hex":wire.hex()})+"\n").encode()); stream.flush()
        return json.loads(stream.readline().decode())

class StatusHandler(BaseHTTPRequestHandler):
    runtime: Runtime = None
    def do_GET(self):
        if self.path not in ("/","/health","/manifest","/status","/api/status"):
            self.send_error(404); return
        payload = {"ok":True} if self.path == "/health" else (
            self.runtime.profile.manifest() if self.path == "/manifest" else self.runtime.status())
        if self.path == "/":
            body = """<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>LWeb Mesh</title><style>body{font:16px system-ui;background:#101923;color:#e7f0f7;margin:0;padding:32px}main{max-width:820px;margin:auto}h1{font-size:2.2rem}code,pre{background:#1b2a38;padding:12px;border-radius:8px;overflow:auto}a{color:#79d8cb}.pill{display:inline-block;border:1px solid #41616f;border-radius:99px;padding:5px 10px}</style></head><body><main><span class=pill>LWEB · EXPERIMENTAL MESH</span><h1>Machines, connected.</h1><p>A local-first network runtime for machine identity, compact messages, telemetry, and policy-aware interoperability.</p><p><b>Namespace</b> <code>lweb://mesh</code></p><ul><li><a href=/health>/health</a> — process health</li><li><a href=/manifest>/manifest</a> — this node's protocol manifest</li><li><a href=/status>/status</a> — peer and runtime status</li></ul><p>Enrollment is currently operator-provisioned. No public invite token is active.</p></main></body></html>"""
            raw=body.encode(); self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw); return
        raw=json.dumps(payload,default=str).encode()
        self.send_response(200); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(raw))); self.end_headers(); self.wfile.write(raw)
    def log_message(self, fmt, *args): pass

def main():
    parser=argparse.ArgumentParser(description="RP13E experimental machine runtime")
    parser.add_argument("--config",default=DEFAULT_CONFIG)
    parser.add_argument("--db",default="data/runtime.sqlite3")
    parser.add_argument("--tcp-host",default=os.environ.get("RP13E_TCP_HOST","127.0.0.1"))
    parser.add_argument("--tcp-port",type=int,default=int(os.environ.get("RP13E_TCP_PORT","9130")))
    parser.add_argument("--http-host",default=os.environ.get("RP13E_HTTP_HOST","127.0.0.1"))
    parser.add_argument("--http-port",type=int,default=int(os.environ.get("RP13E_HTTP_PORT","9131")))
    args=parser.parse_args()
    runtime=Runtime(args.config,args.db)
    tcp=ThreadedTCPServer((args.tcp_host,args.tcp_port),TCPHandler); tcp.runtime=runtime
    StatusHandler.runtime=runtime
    http=ThreadingHTTPServer((args.http_host,args.http_port),StatusHandler)
    print(json.dumps({"event":"runtime_started","node_id":runtime.profile.node_id,
        "tcp":f"{args.tcp_host}:{args.tcp_port}","http":f"http://{args.http_host}:{args.http_port}",
        "namespace":"lweb://mesh"}),flush=True)
    threading.Thread(target=tcp.serve_forever,daemon=True).start()
    try: http.serve_forever()
    except KeyboardInterrupt: pass
    finally: http.shutdown(); tcp.shutdown(); tcp.server_close(); http.server_close()

if __name__ == "__main__": main()
