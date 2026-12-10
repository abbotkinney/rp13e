# R-LINK Milestones 1–7

**Milestone status is based on committed source and documents, not on hardware assumptions.**

| Milestone | Deliverable | Status |
|---|---|---|
| 1. Foundation | Seven subsystem boundaries, adapter C ABI, MAC ownership contract, imported source snapshots | Foundation committed; conformance pending |
| 2. Reverse-pointer routing | Route record schema, route-cost policy, deterministic Rust route selector | Initial implementation committed; tests included, execution pending |
| 3. Compression intelligence | Profile registry, dictionary compatibility fields, CPU/GPU/embedded execution policy | Contract and tables committed; codec implementation pending |
| 4. Chirp Bridge integration | Source snapshot, message-kind mapping, daemon/UI provenance and adapter plan | Reference copied; runtime adapter pending |
| 5. Transport adapters | Capability/ownership registry and adapter contracts for Meshtastic, Reticulum/RNode, direct SX126x, Wi-Fi/Ethernet | Contracts committed; live adapters pending |
| 6. Application gateway | Service registry and common request envelope, content transfer, event, presence and local RPC catalog | Registry/contract committed; handlers pending |
| 7. Spectrum intelligence | Venice airtime-gate source snapshot, radio capability/policy schema, LoRa airtime estimator and direct-radio airtime governor | Foundation committed; real sensing/driver and verified regional profiles pending |

## Verification truth

- The original R-LINK C header received a C99 smoke check in the earlier foundation milestone.
- This milestone adds Rust unit tests in source, but they have not been executed in a Rust toolchain during this GitHub-only edit.
- No live radio, spectrum scan, multi-node route, Meshtastic, Reticulum or direct SX126x test is claimed.
- No project has been merged into main; work remains on `feat/rlink-foundation`.
