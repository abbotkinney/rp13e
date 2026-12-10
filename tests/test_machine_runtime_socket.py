import tempfile
import threading
import unittest
from pathlib import Path

from machine_runtime import Runtime, ThreadedTCPServer, TCPHandler, load_config, send_frame

class MachineRuntimeSocketTests(unittest.TestCase):
    def test_two_independent_runtime_configs_exchange_authenticated_frame(self):
        root = Path(__file__).resolve().parents[1]
        config_a = root / "config" / "machine-a.example.json"
        config_b = root / "config" / "machine-b.example.json"
        with tempfile.TemporaryDirectory() as tmp:
            runtime_b = Runtime(str(config_b), str(Path(tmp) / "node-b.sqlite3"))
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

    def test_replay_counter_survives_runtime_restart(self):
        root = Path(__file__).resolve().parents[1]
        config_b = root / "config" / "machine-b.example.json"
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "node-b.sqlite3")
            first = Runtime(str(config_b), db)
            first.peer.replay_state.last_rx_ctr = 17
            with first._connect_db() as conn:
                conn.execute("UPDATE peer_state SET last_rx_counter=17 WHERE peer_id=1001")
            restarted = Runtime(str(config_b), db)
            self.assertEqual(restarted.peer.replay_state.last_rx_ctr, 17)

if __name__ == "__main__":
    unittest.main()
