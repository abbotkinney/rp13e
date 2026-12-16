# R-LINK build status

**Repository state:** merged into `main` by PR #13 on 2026-12-16.
**Merge commit:** `2a3a5c1716d5e2a12488835e0db50b3b9114caea`.

## Present in main

- C interface contracts for transport, routing, spectrum, compression, and gateway requests.
- JSON registries for transports, channel-access ownership, adapter capabilities, route policy, gateway services, Chirp mappings, compression profiles, and spectrum policy.
- Rust foundation for adapter ownership validation, route selection, MTU/dictionary-aware encoding choice, and LoRa airtime estimation/budgeting.
- Python gateway collector, SQLite store, expiring outbox, gateway agent, and Reticulum/RNode adapter.
- Standalone LoRa Room dashboard and local Docker Compose setup.
- Reference-only snapshots are explicitly not active runtime dependencies.

## Verification boundary

- The latest two recorded GitHub Actions checks on the PR #13 head completed successfully.
- Those checks were on the PR head before the merge commit. The merge commit itself still needs a fresh CI run.
- No hardware/RF/BLE/live Reticulum/KISS/WireGuard or over-the-air tests are claimed.
- Gateway-reported telemetry is not hardware validation.

## Not production-ready

- The C headers are interface contracts, not complete radio drivers.
- The Rust core is a foundation, not a complete production routing runtime.
- Transport adapters still require real device/runtime integration and independent validation.
- Public API privacy, complete schema validation, gateway inventory expiry, subscription authorization, and durable delivery idempotency remain open.
- Public enrollment and privileged radio operations remain disabled. Do not expose the collector/dashboard as a public production service.

RP-13E wire-runtime gaps are tracked separately in
[docs/RECOVERY-AND-IMPLEMENTATION-GAPS.md](../docs/RECOVERY-AND-IMPLEMENTATION-GAPS.md).
