# R-LINK build status

- Branch: feat/rlink-foundation; draft PR #13 remains open and unmerged.
- R-LINK is being stabilized as a standalone subsystem. Venice Bridge integration is deferred: the Rust crate no longer exports or compiles its Venice protocol modules/adapters. The archived reference snapshot is non-executable context only.
- Latest verified CI before this stabilization commit: Rust tests 84 passed; strict Clippy passed; table validation passed; Python syntax passed. Collector unit tests failed (4 errors) because the fake Reticulum Packet omitted the runtime `ENCRYPTED_MDU` constant and receipt behavior. This is corrected in the current change; fresh CI is required.
- Collector and Docker deployment use Python standard library and SQLite; no paid cloud or account signup is required.
- Gateway-reported telemetry is not hardware validation. No RF/signal tests, BLE session tests, live Reticulum instance tests, KISS/TNC tests, WireGuard peer tests, or over-the-air tests are performed or claimed.
- Public API privacy, event schema completeness, gateway inventory expiry, and durable retry/idempotency remain stabilization work; do not treat the room as production-public or expose it to the internet.
