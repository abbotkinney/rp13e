# R-LINK Envelope and Admission Milestone — status

**Branch:** feat/rlink-envelope-admission-v1  
**Status:** specification and integration-contract milestone committed; runtime implementation and conformance remain pending.

## Delivered in this branch

- Deterministic logical-envelope ownership and CBOR/fixed-format division.
- Explicit 13-byte RP13 and 19-byte experimental RP13E x256 compatibility boundaries.
- Evidence-based capability interview contract and weighted qualification model. The earlier MCP interview/semantic-registry implementation remains on experiment/machine-semantic-registry-v0.1 and is not yet merged or ported into this branch.
- L0-L5 admission tiers and independent capability grants.
- Semi-public enrollment lifecycle and G0-G8 security gates.
- LWeb API boundary and optional e-ink / LED matrix peripheral contract.
- Reference envelope vectors and proposed admission-policy JSON.

## Not claimed complete

- No RP13 or RP13E wire bytes/opcodes changed.
- No production cryptographic profile has been selected or reviewed.
- Existing x256 24-bit tag remains experimental and is not approved for semi-public enrollment.
- No persistent replay store or production key provisioning was implemented in this milestone.
- No C/C++/Rust/JavaScript common codec has been added or proven by these specification commits.
- No hardware display, radio or physical transport tests were run.
- No public enrollment, relay, or privileged worker authority was enabled.
- LWeb remains a placeholder repository; its integration contract is documented separately.

## Next implementation gates

1. Select and review the production authenticated-encryption profile and nonce/counter lifecycle.
2. Implement the canonical logical-envelope reference codec and exact test vectors.
3. Port the MCP Machine Capability Interview and semantic-registry prototype from experiment/machine-semantic-registry-v0.1, then extend it to emit signed evidence and qualification reports.
4. Connect qualification to RPRL/RPFS through reviewed, explicitly approved mappings; preserve dry-run default.
5. Add persistent replay protection, key rotation/revocation and downgrade tests.
6. Add host software mocks for e-ink/LED event mapping; physical testing remains a separate owner-run step.
7. Only after G0-G8 evidence and owner approval may semi-public enrollment be considered.
