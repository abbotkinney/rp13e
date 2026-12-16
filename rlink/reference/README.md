# Imported project references

These are source snapshots copied from repositories owned by the same project owner so R-LINK can be developed against concrete existing work without rewriting or moving the original projects.

## Chirp Bridge
Source: https://github.com/abbotkinney/chirp-bridge (main, inspected 2026-12-10)

Copied: root README, root PWA index/manifest/service worker, Cargo workspace manifest, cb-router manifest and source files, cb-daemon manifest and source modules (Axum entry point, blob API, ESC/POS and MBTiles), daemon integration note, and V1 foundation specification.

The Chirp Bridge index is retained as a reference UI. Its band selector and waterfall are UI concepts; they do not prove that multi-band RF switching, spectrum sensing, or a multi-band transceiver is implemented. The Rust router has a 13-byte header-size constant, message-kind registry, COBS framing and subject hash. Its payload helper is currently a placeholder and its radio band table contains labels only.

## Venice Bridge (deferred; reference only)
Source: https://github.com/abbotkinney/venice-bridge (main, inspected 2026-12-10)

A historical source snapshot is retained under `venice-bridge/` for provenance and later study only. It is not compiled, linked, instantiated, or required by R-LINK. No BLE boundary or Venice Bridge runtime is assumed available. Do not add a dependency or integration until that separate project is explicitly ready and the user reopens this scope.

The source contains an airtime governor in `lora_link/src/gate.rs` (estimation, priority classes and token-bucket budgeting). This is not a complete spectrum manager. R-LINK's Spectrum subsystem remains an independent contract.

## Copying policy

- These are snapshots for reference and adaptation, not a claim that they are already integrated or validated inside R-LINK.
- Preserve original project source and history; do not delete or rename original repositories.
- Any code adapted into production R-LINK must have explicit provenance and its own tests.
- The Venice Bridge airtime gate contains comments that explicitly label some regional radio assumptions as unverified. Do not treat those comments or constants as legal advice or as an enabled transmission profile.
- Chirp Bridge's 433/868/915 MHz and 2.4/5/6 GHz labels are identifiers only, not permission or hardware capability declarations.
