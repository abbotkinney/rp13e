# RPFS fsm.bin v1

**Status:** experimental schema and Python reference implementation; not normative RFC text or ESP32 firmware conformance. **Branch:** `research/x64-x256-density` in RP-13E only.

## Binary encoding

All integers are unsigned big-endian. The file is exactly `12 + 8 * transition_count` bytes.

### Header (12 bytes)

| Offset | Size | Field | Rule |
|---:|---:|---|---|
| 0 | 4 | magic | ASCII `RPFS` |
| 4 | 1 | schema_ver | `1` |
| 5 | 1 | reserved | MUST be zero |
| 6 | 2 | transition_count | u16 BE, range 1..1024 |
| 8 | 4 | table_digest | BLAKE2s-32, `digest_size=4`, over transition body only |

### Transition record (8 bytes)

Encoding `>BBBBHH`:

| Record offset | Size | Field | Rule |
|---:|---:|---|---|
| 0 | 1 | current_state | u8 |
| 1 | 1 | event_id | u8 |
| 2 | 1 | next_state | u8 |
| 3 | 1 | variant_id | must identify an installed local RPEX variant |
| 4 | 2 | action_id | u16; zero means no-op; nonzero must exist in compiled firmware primitive registry |
| 6 | 2 | action_arg | u16 bounded argument interpreted only by that primitive |

Records MUST be strictly increasing by `(current_state,event_id)`. Duplicate pairs are invalid. The compiler sorts input; the parser rejects noncanonical ordering. A missing pair returns `NO_TRANSITION`, preserving state and invoking no action.

## Authority and event admission

- Network events occupy `0x00..0x7F`; event_id is the opcode. They MUST pass, in order, RPRL `authorize_opcode`, `authorize_locked_update`, and the per-peer `TokenBucket.admit` before FSM lookup. No denied event may look up a transition, invoke a handler, or mutate state.
- Internal events occupy `0x80..0xFF`. Timer ticks and similar local events MUST enter only through the trusted local API and an explicit local event allowlist. They are not network frames, do not claim peer authentication, and do not run network peer admission. A network caller presenting an internal event ID is rejected.
- The API's `trusted_local` flag is a reference-model boundary, not a secure hardware capability. Firmware must enforce this boundary in its call graph/RTOS ownership, not trust a packet field.
- The local RPRL rule is selected by `ctx_sel`; its effective opcode mask remains the intersection of peer capability and rule mask.

## Bounded actions and commit

The binary file cannot contain code. Nonzero action IDs are dispatch selectors into a locally compiled primitive registry; action arguments are bounded u16 values. Unknown IDs are rejected. Variant IDs are checked against the locally installed RPEX set before dispatch. The Python runtime accepts a handler map supplied by the application as the local registry; production firmware must compile and freeze the equivalent registry.

The reference runtime invokes the registered action first and updates `current_state` only if the handler reports success. A missing handler, exception, explicit `False`, failed admission, or missing transition leaves state unchanged. Action handlers that touch external hardware must themselves provide transactional or idempotent semantics: the reference runtime cannot roll back a partially completed physical side effect. Action ID zero skips dispatch but still allows the configured state transition.

## C99 implementation scope

`tests-c/test_rpfs.c` is an allocation-free structural validator and binary-search lookup fixture. It validates framing, count, strict key order, and uses caller-supplied installed-variant and primitive-ID bitsets to reject unknown references. It does not execute actions or verify BLAKE2s; Python performs the digest check in CI.

## Limitations

This package is a host reference/schema test, not ESP32 firmware integration. Flash atomicity, reset recovery, real hardware primitive semantics, secure local-event provenance, and production RPEX/RPRL loading remain firmware work.
