# Chirp Bridge

Offline-first multi-band binary mesh terminal.

## Version 1 — Three-tier foundation

V1 keeps the system deliberately small:

1. **Source/build/release:** Git repository, CI validation and a static PWA release.
2. **Application services:** the Rust/Axum daemon, SQLite device registry and local blob storage.
3. **Network core:** the Rust `cb-router` protocol primitives, with replaceable transport adapters.

See [the V1 foundation specification](docs/V1_THREE_TIER_FOUNDATION.md).

## Static PWA

The root `index.html`, `manifest.json` and `sw.js` form the installable offline-capable client. The free Render static site publishes these files from `main`: https://chirp-bridge-v1.onrender.com.

**Important:** The static site serves files only. It does not host the Axum API, SQLite database or blob files. The browser's enrollment and blob API calls require the UI to be served from the same origin as the Axum daemon. The static preview therefore does not provide cloud enrollment or blob storage.

## Local daemon

The same UI is available at `client/index.html` for the Rust daemon. The daemon serves the client and API on the same origin. For local development, configure secrets and a blob directory before starting it:

```sh
export CHIRP_ENROLLMENT_SECRET="$(openssl rand -hex 32)"
export CHIRP_ADMIN_SECRET="$(openssl rand -hex 32)"
export CHIRP_BLOB_DIR="./var/chirp-blobs"
cargo run -p cb-daemon
```

The default listener is port 8080. Keep secrets private. This is a local development baseline, not a hardened public deployment.

## $0 operating rule

No paid Render services, paid disks, paid sandboxes, trial-credit hosting, automatic upgrades or overages. Keep cloud features within free quotas and pause them when a quota is exhausted. Local functionality should remain usable.

## Version 2

The future V2 roadmap is provider-independent source mirrors, interchangeable backend providers, Iroh/libp2p transport adapters and IPFS/Kubo/Helia content distribution. Those are intentionally not V1 dependencies.
