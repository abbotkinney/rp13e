# R-LINK build status

- Branch: feat/rlink-foundation; draft PR #13.
- Integration CI run 195 passed on commit 9e99a02: 81 Rust tests, 9 Python tests, strict Clippy, Python syntax checks, all JSON registry validation and C99 header smoke check.
- After that green run, concrete PacketBoundary implementations were added for the existing Venice Bridge Meshtastic NodeLink and MeshCore McLink state machines. The Meshtastic adapter supports node-number unicast and configured-channel broadcast; MeshCore currently supports channel datagram broadcast only.
- The executable Reticulum native adapter attaches to an existing RNS shared instance, enforces a destination allowlist and maps PacketReceipt status into the gateway outbox. Fake-RNS tests are included; no radio was accessed.
- The latest PacketBoundary changes need a fresh CI result before the branch can be marked fully green.
- Collector and Docker deployment use Python standard library and SQLite; no paid cloud or account signup is required.
- The room page is stateless; gateway events, local collector SQLite and gateway outbox provide live data and message delivery handoff.
- No hardware RF/signal tests, BLE session tests, live Reticulum instance tests, KISS/TNC tests, WireGuard peer tests, or over-the-air tests are performed or claimed.
