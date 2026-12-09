# RP-13E v2 Cross-Runtime Interoperability

**Status:** implementation target; conformance not yet demonstrated  
**Target runtimes:** Python 3.11+, ES2022 JavaScript, C99 host, ESP32 FreeRTOS  
**Target binary assets:** `anchors.bin`, `atoms.bin` (RPAT), `tables.bin` (RPEX)  
**Reference report date:** 2026-12-08

## 1. Purpose

This repository implements RP-13E v2 independently of the RP-13 v1 repository. The long-term goal is a shared byte-exact contract implemented by Python, browser JavaScript, host C99, and ESP32 firmware. RP-13 v1 interoperability will be validated separately; no v1 implementation or wire-format change is implied by this document.

The supplied RP-13 v1 & RP-13E v2 Interoperability Report is treated as the **acceptance target**, not as evidence that this repository has already passed the listed tests. A PASS may be recorded only after the corresponding test has been run against the checked-in implementation and its output retained.

## 2. Required deterministic behavior

### 2.1 Tuple evaluation and atomic slot writes

1. Resolve pointer tuples in ascending tuple index: `atom_0`, `atom_1`, `atom_2`, and any profile-defined continuation.
2. A zero atom ID terminates the tuple. Any later nonzero atom ID is invalid and returns `DROP_PREREQ_MISMATCH`.
3. Expand all outputs into a staging buffer before mutating page state.
4. If multiple outputs target the same slot in one bundle, later tuple/output order wins.
5. Commit the staged writes once, only after every tuple, lookup, bound, and output validates. Any failure leaves all page slots unchanged.

### 2.2 Shared hard limits

| Constant | Normative value |
|---|---:|
| `MAX_STAGED_WRITES` | 16 |
| `MAX_SLOT_BYTES` | 63 UTF-8 bytes |
| C slot storage | 64 bytes including NUL |
| `MAX_DIR_PAGES` | 32 |

All runtimes must measure encoded UTF-8 byte length, not Unicode code-point count or JavaScript UTF-16 code-unit count. A value exceeding 63 UTF-8 bytes rejects the entire frame with `DROP_PREREQ_MISMATCH`; implementations must not truncate. When the page directory is full, evict the active page with the earliest `expires_at`; tie-breaking must be specified identically by all runtimes before conformance is claimed.

### 2.3 Admission and routing order

Every admitted packet follows this order:

1. Gate 0: frame/version validation, RP-13E authentication, replay protection, and anti-downgrade.
2. Gate 1: sender identity and per-peer opcode/context/template/page capability checks.
3. Gate 2: prerequisites, dictionary/table compatibility, tuple validity, and resource bounds.
4. Gate 3: lease validation/renewal.
5. Route by destination class:
   - Unicast `0x0001..0xFEFF`: may update peer/page directory state and may relay when relay capability and forwarding policy permit.
   - Service Anycast `0xFF00..0xFFFE`: must never allocate peer or page-directory entries. A locally registered handler gets first opportunity; otherwise an eligible relay forwards the original frame unchanged; otherwise reject/ignore according to the service policy.
   - `0x0000` and `0xFFFF`: invalid/reserved.

Anycast IDs must not be accepted as personal node IDs in `HELLO_BEACON` or `KEYFRAME_GPS`.

## 3. Binary table contract

Expansion rules are data, not runtime-specific hardcoded logic. The RPEX table in `tables.bin` is the shared source of expansion mappings. Each runtime must validate the RPEX format/version, declared lengths, bounds, and CRC-32 fingerprint before using it. The exact RPEX byte layout, integer endianness, record ordering, and CRC coverage must be specified in a versioned binary-format document before binary fixtures are frozen.

The same compatibility checks apply to the RPAT atom dictionary and anchor table. CRC-32 is a compatibility/error-detection fingerprint, not a cryptographic integrity mechanism.

## 4. Anycast wire-format decision — profile selected

The destination encoding is now specified by `anycast-action-v1`: the receiver selects the profile from its locally provisioned `(tpl_id, btn_id)` action schema; bytes 5..6 of the existing `0x22 WEB_ACTION` frame carry a big-endian Anycast destination; bytes 7..12 carry the six-byte service argument. Bytes 3..4 remain the unicast origin `sender_id`. The `opaque-arg-v1` profile preserves all eight argument bytes unchanged.

Normative details: [`docs/ANYCAST-ACTION-V1.md`](ANYCAST-ACTION-V1.md). Byte-exact vectors: [`vectors/vectors_anycast_0x22.json`](../vectors/vectors_anycast_0x22.json). Registry: [`registry/rp13-registry.json`](../registry/rp13-registry.json).

The wire-format design blocker is resolved at the specification level. Runtime implementation and cross-language conformance remain NOT RUN until the handlers and shared vectors are implemented and executed.

## 5. Conformance matrix and evidence

The following categories are required. Counts are populated from actual checked-in vectors, not copied from a report.

| Category | Python | Browser JS | C99 host | ESP32 build |
|---|---|---|---|---|
| Frame/version validation | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| Identity, prereq, bounds, lease gates | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| RPAT atom-sentinel and 64× bundle isolation | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| RP-13E v2 authentication, replay, anti-downgrade | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| RPEX multi-pointer expansion and atomic commit | NOT RUN | NOT RUN | NOT RUN | NOT RUN |
| Anycast action profile parsing and dispatch | NOT RUN | NOT RUN | NOT RUN | NOT RUN |

A category becomes PASS only when:
- the same normative JSON vectors are consumed by each applicable runtime;
- the result code and all resulting slot/page mutations match exactly;
- malformed and boundary cases are included;
- the test command and successful output are recorded in CI or a checked-in test report.

## 6. Planned repository layout

```
rp13e/
  RFC0001-DRAFT.md
  RP13E-v2-DRAFT.md
  docs/
    INTEROPERABILITY.md
    BINARY-FORMATS.md
    WIRE-DECISIONS.md
  registry/
    rp13-registry.json
  vectors/
    vectors_rp13e.json
    vectors_capabilities.json
    vectors_expansion.json
  python/
    unified_engine.py
    rp13_atoms.py
    rp13_rpex.py
  js/
    rp13_atoms.js
    rp13_rpex.js
  c/
    rp13_core.h
    rp13_core.c
    rp13_atoms.h
    rp13_atoms.c
    rp13_rpex.h
    rp13_rpex.c
  esp32/
    esp32_rp13_task.c
  tests/
  Makefile
```

## 7. RP-13 v1 follow-on

The v1 repository will receive its own independently validated implementation and report later. Shared test vectors and format definitions may be reused only where the v1 and v2 wire contracts explicitly define the same behavior. RP-13E-specific authentication, context, and destination semantics must not leak into v1.
