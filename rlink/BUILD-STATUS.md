# R-LINK build status

- Branch: `feat/rlink-foundation`; draft PR #13.
- Rust foundation suite previously had 11 passing tests; new tests cover route learning, multi-transport selection, Meshtastic/MeshCore wrapper compilation, Reticulum allowlisting, ham policy and Chirp dispatch.
- CI run 103 failed during Rust compilation because the vendored MeshCore test referenced the Venice beacon module from the wrong module path. The beacon source has now been vendored and the reference corrected.
- CI now also runs Python bytecode compilation, gateway collector API tests, JSON registry validation and C99 header syntax checks.
- Latest integration CI result is pending; no green result is claimed until all jobs pass.
- Collector and Docker deployment use only Python standard library and SQLite; no paid cloud or account signup is required.
- The room page is a stateless frontend; gateway events, local collector SQLite and gateway outbox provide live data and message delivery handoff.
- No hardware RF/signal tests, BLE session tests, Reticulum live instance tests, KISS/TNC tests, or over-the-air tests are performed or claimed.
