# Chirp Bridge V1 — Three-Tier Foundation

V1 is intentionally smaller than the proposed V2 distributed architecture.

## Tier 1 — Source, builds and releases
- GitHub is the primary source repository and review location.
- GitHub Actions validates the PWA and Rust workspace.
- Keep portable source archives and checksums for future independent mirrors.
- GitHub Pages serves only the static PWA; it does not host the Rust API.

## Tier 2 — Application services
- The Axum service provides device enrollment, per-device bearer credentials, revocation and authenticated blob transfer.
- SQLite stores device-token hashes; blob files are stored on the local filesystem.
- Run this service locally on a developer machine or a node we control for V1.
- Do not deploy to paid Render, paid sandboxes, or trial-credit hosting.
- Do not expose the local API publicly without HTTPS, secret management, backups, rate limiting and an explicit deployment decision.

## Tier 3 — Rust network core
- `cb-router` owns Chirp frame/message definitions, COBS framing and routing primitives.
- `cb-daemon` hosts the local application/API adapter.
- Transport adapters remain replaceable; V1 does not require IPFS, Iroh or libp2p.
- Radio hardware and multi-node routing are not complete until tested with actual devices.

## $0-only operating rules
1. No paid services, paid sandboxes, trial rollovers, automatic overages or billing fallback.
2. Stop cloud activity when a free quota is exhausted.
3. Preserve local functionality where possible.
4. Never share credentials with Venice Bridge.
5. CI success is not proof of radio hardware operation or public API deployment.

## V1 acceptance gates
- PWA validation passes.
- Rust formatting, build, tests and Clippy pass on the same commit.
- Static PWA can be published without embedding API secrets.
- Local Axum API passes enrollment, blob upload/download, invalid invite and revocation tests.
- Documentation distinguishes static-hosted mode from local API mode.

## Version 2
Provider-independent source mirrors, interchangeable backend providers, Iroh/libp2p transport adapters and IPFS/Kubo/Helia content distribution are V2 roadmap items, not V1 dependencies.
