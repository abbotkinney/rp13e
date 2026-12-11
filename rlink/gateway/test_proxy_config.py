from pathlib import Path
import unittest

class ProxyConfigTests(unittest.TestCase):
    def test_caddy_proxy_is_exact_read_only_allowlist(self):
        config = (Path(__file__).resolve().parents[2] / "docs" / "rlink-private-proxy.Caddyfile.example").read_text(encoding="utf-8")
        self.assertNotIn("handle_path /rlink/*", config)
        self.assertIn("path /rlink/public/api/v1/snapshot", config)
        self.assertIn("path /rlink/private/api/v1/snapshot", config)
        self.assertIn("path /rlink/private/api/v1/events", config)
        self.assertIn("method GET", config)
        self.assertIn("/api/v1/operator/snapshot", config)
        self.assertIn('header_up Authorization "Bearer {$RLINK_ROOM_TOKEN}"', config)
        self.assertIn('header_up -Authorization', config)
        self.assertIn('respond /rlink/* "Not Found" 404', config)

if __name__ == "__main__":
    unittest.main()
