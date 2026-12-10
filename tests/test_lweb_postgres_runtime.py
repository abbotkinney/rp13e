import base64
import json
import os
import tempfile
import threading
import time
import urllib.request
import urllib.error
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

class PostgreSQLRuntimeRevocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.environ.get("DATABASE_URL"):
            raise unittest.SkipTest("DATABASE_URL is required for PostgreSQL integration")
        cls.token = "pg-test-admin-token-" + ("x" * 40)
        cls.env = patch.dict(os.environ, {"LWEB_ADMIN_TOKEN": cls.token, "LWEB_ENROLLMENT_ENABLED":"true"})
        cls.env.start()
        import lweb_enrollment as enrollment
        cls.enrollment = enrollment
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), enrollment.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:%d" % cls.server.server_port
        cls.root = Path(__file__).resolve().parents[1]
        cls.tmp = tempfile.TemporaryDirectory()
        from machine_runtime import Runtime, ThreadedTCPServer, TCPHandler, load_config, send_frame
        cls.Runtime, cls.ThreadedTCPServer, cls.TCPHandler = Runtime, ThreadedTCPServer, TCPHandler
        cls.load_config, cls.send_frame = load_config, staticmethod(send_frame)
        cls.runtime = Runtime(str(cls.root / "config" / "machine-b.example.json"),
                              str(Path(cls.tmp.name) / "ignored.sqlite3"))
        cls.tcp = ThreadedTCPServer(("127.0.0.1", 0), TCPHandler)
        cls.tcp.runtime = cls.runtime
        cls.tcp_thread = threading.Thread(target=cls.tcp.serve_forever, daemon=True)
        cls.tcp_thread.start()
        _, cls.profile_a, cls.peer_b = load_config(str(cls.root / "config" / "machine-a.example.json"))
        status, invitation = cls.request("/api/invitations", {}, "Bearer " + cls.token)
        if status != 201:
            raise RuntimeError("failed to create CI invitation: %r" % invitation)
        public_key = base64.b64encode(bytes(range(32))).decode()
        status, cls.machine = cls.request("/api/enroll", {
            "invite_token": invitation["invite_token"],
            "machine_name": "ci-node-a",
            "ed25519_public_key": public_key,
            "node_id": 1001,
        })
        if status != 201:
            raise RuntimeError("failed to enroll CI peer: %r" % cls.machine)

    @classmethod
    def request(cls, path, body=None, auth=None):
        raw = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(cls.base + path, data=raw,
            headers={"Content-Type":"application/json", **({"Authorization":auth} if auth else {})})
        try:
            with urllib.request.urlopen(req) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "tcp"):
            cls.tcp.shutdown(); cls.tcp.server_close(); cls.tcp_thread.join(timeout=2)
        if hasattr(cls, "server"):
            cls.server.shutdown(); cls.server.server_close(); cls.thread.join(timeout=2)
        if hasattr(cls, "env"): cls.env.stop()
        if hasattr(cls, "tmp"): cls.tmp.cleanup()

    def test_shared_postgres_registry_allows_active_peer_then_blocks_revoked_peer(self):
        first = self.send_frame("127.0.0.1", self.tcp.server_address[1],
            self.profile_a, self.peer_b.key, metric_id=1, value="12.34",
            timestamp_offset_s=7, counter=1)
        self.assertEqual(first["type"], "ack")
        self.assertTrue(first["accepted"])
        self.assertEqual(self.runtime.status()["persisted_events"], 1)

        status, revoked = self.request("/api/machines/" + self.machine["enrollment_id"] + "/revoke",
            {"reason":"ci_revocation_test"}, "Bearer " + self.token)
        self.assertEqual(status, 200)
        self.assertTrue(revoked["changed"])

        with self.assertRaises(RuntimeError):
            self.send_frame("127.0.0.1", self.tcp.server_address[1],
                self.profile_a, self.peer_b.key, metric_id=1, value="56.78",
                timestamp_offset_s=8, counter=2)
        self.assertEqual(self.runtime.status()["persisted_events"], 1)
        self.assertEqual(self.runtime.frames_rejected, 1)
        self.assertFalse(self.runtime.status()["peer"]["trusted"])
        self.assertEqual(self.runtime.status()["peer"]["identity_status"], "revoked")

if __name__ == "__main__":
    unittest.main()
