# Imported project references

These are source snapshots copied from repositories owned by the same project owner so R-LINK can be developed against concrete existing work without rewriting or moving the original projects.

## Chirp Bridge
Source: https://github.com/abbotkinney/chirp-bridge (main, inspected 2026-12-10)

Copied: root README, root PWA index/manifest/service worker, Cargo workspace manifest, cb-router manifest and source files, cb-daemon manifest and source modules (Axum entry point, blob API, ESC/POS and MBTiles), daemon integration note, and V1 foundation specification.

The Chirp Bridge index is retained as a reference UI. Its band selector and waterfall are UI concepts; they do not prove that multi-band RF switching, spectrum sensing, or a multi-band transceiver is implemented. The Rust router has a 13-byte header-size constant, message-kind registry, COBS framing and subject hash. Its payload helper is currently a placeholder and its radio band table contains labels only.

## Venice Bridge
Source: https://github.com/abbotkinney/venice-bridge (main, inspected 2026-12-10)

Copied: the `lora_link` module sources for gate/airtime budgeting, beacon, Meshtastic wire codec, Meshtastic node link, MeshCore companion protocol, ham mode and KISS/AX.25/APRS.

No file named Spectrum Manager was present in the inspected Venice Bridge repository tree. The closest implemented spectrum/radio-management work is `lora_link/src/gate.rs`: airtime estimation, priority classes, token-bucket airtime budgeting and tests. That is an airtime governor, not a complete spectrum manager. R-LINK's Spectrum subsystem is therefore built as a new contract around this existing work.

## Copying policy

- These are snapshots for reference and adaptation, not a claim that they are already integrated or validated inside R-LINK.
- Preserve original project source and history; do not delete or rename original repositories.
- Any code adapted into production R-LINK must have explicit provenance and its own tests.
- The Venice Bridge airtime gate contains comments that explicitly label some regional radio assumptions as unverified. Do not treat those comments or constants as legal advice or as an enabled transmission profile.
- Chirp Bridge's 433/868/915 MHz and 2.4/5/6 GHz labels are identifiers only, not permission or hardware capability declarations.
