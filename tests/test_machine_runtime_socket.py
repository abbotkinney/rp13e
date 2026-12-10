import base64
import hashlib
import tempfile
import time
import threading
import unittest
from pathlib import Path

from machine_runtime import Runtime, ThreadedTCPServer, TCPHandler, load_config, send_frame

class MachineRuntimeSocketTests(unittest.TestCase):
    def seed_peer(self, runtime, node_id):
        invite_id = "test-invite-%s" % node_id
        public_key = bytes((node_id + i) % 256 for i in range(32))
        with runtime._connect_db() as db:
            db.execute("INSERT INTO invitations(invite_id,token_hash,created_at,expires_at) VALUES(?,?,?,?)",
                       (invite_id, hashlib.sha256(invite_id.encode()).hexdigest(), int(time.time()), int(time.time()) + 3600))
            db.execute("""INSERT INTO machines
                (enrollment_id,machine_name,public_key_b64,key_fingerprint,enrolled_at,invite_id,status,node_id)
                VALUES(?,?,?,?,?,?,?,?)""",
                ("test-enrollment-%s" % node_id, "test-node-%s" % node_id,
                 base64.b64encode(public_key).decode(), hashlib.sha256(public_key).hexdigest(),
                 int(time.time()), invite_id, "active", node_id))
    def test_two_independent_runtime_configs_exchange_authenticated_frame(self):
        root = Path(__file__).resolve().parents[1]
        config_a = root / "config" / "machine-a.example.json"
        config_b = root / "config" / "machine-b.example.json"
        with tempfile.TemporaryDirectory() as tmp:
            runtime_b = Runtime(str(config_b), str(Path(tmp) / "node-b.sqlite3"))
            self.seed_peer(runtime_b, 1001)
            _, profile_a, peer_b = load_config(str(config_a))
            server = ThreadedTCPServer(("127.0.0.1", 0), TCPHandler)
            server.runtime = runtime_b
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                response = send_frame("127.0.0.1", server.server_address[1],
                    profile_a, peer_b.key, metric_id=1, value="12.34",
                    timestamp_offset_s=7, counter=1)
                self.assertEqual(response["type"], "ack")
                self.assertTrue(response["accepted"])
                self.assertEqual(response["record"]["sender_id"], 1001)
                self.assertEqual(response["record"]["metric"], "system.cpu.user")
                self.assertEqual(response["record"]["value"], "12.34")
                self.assertEqual(runtime_b.status()["persisted_events"], 1)
                self.assertEqual(runtime_b.status()["peer"]["last_rx_counter"], 1)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


    def test_revoked_identity_is_rejected_before_challenge(self):
        root = Path(__file__).resolve().parents[1]
        config_a = root / "config" / "machine-a.example.json"
        config_b = root / "config" / "machine-b.example.json"
        with tempfile.TemporaryDirectory() as tmp:
            runtime_b = Runtime(str(config_b), str(Path(tmp) / "node-b.sqlite3"))
            self.seed_peer(runtime_b, 1001)
            with runtime_b._connect_db() as db:
                db.execute("UPDATE machines SET status='revoked' WHERE node_id=?", (1001,))
            _, profile_a, peer_b = load_config(str(config_a))
            server = ThreadedTCPServer(("127.0.0.1", 0), TCPHandler)
            server.runtime = runtime_b
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with self.assertRaises(RuntimeError):
                    send_frame("127.0.0.1", server.server_address[1],
                        profile_a, peer_b.key, metric_id=1, value="12.34",
                        timestamp_offset_s=7, counter=1)
                self.assertEqual(runtime_b.status()["persisted_events"], 0)
                self.assertEqual(runtime_b.frames_rejected, 1)
                self.assertFalse(runtime_b.status()["peer"]["trusted"])
                self.assertEqual(runtime_b.status()["peer"]["identity_status"], "revoked")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_replay_counter_survives_runtime_restart(self):
        root = Path(__file__).resolve().parents[1]
        config_b = root / "config" / "machine-b.example.json"
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "node-b.sqlite3")
            first = Runtime(str(config_b), db)
            first.peer.replay_state.last_rx_ctr = 17
            with first._connect_db() as conn:
                conn.execute("UPDATE peer_state SET last_rx_counter=17 WHERE receiver_id=1002 AND peer_id=1001")
            restarted = Runtime(str(config_b), db)
            self.assertEqual(restarted.peer.replay_state.last_rx_ctr, 17)

if __name__ == "__main__":
    unittest.main()
