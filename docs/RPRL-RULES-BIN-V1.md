# RPRL rules.bin v1

**Status:** experimental schema + Python reference implementation; not yet normative RFC text or firmware conformance.  
**Branch:** `research/x64-x256-density` in RP-13E only.

## Encoding

All integers are unsigned and big-endian. File length is exactly 524 bytes.

### Header (12 bytes)

| Offset | Size | Field | Rule |
|---:|---:|---|---|
| 0 | 4 | magic | ASCII `RPRL` |
| 4 | 1 | schema_ver | `1` |
| 5 | 1 | entry_count | `32` |
| 6 | 2 | reserved | MUST be zero |
| 8 | 4 | table_digest | BLAKE2s-32, digest_size=4, over body only |

### Body (512 bytes)

Exactly 32 records, index = ctx_sel (0..31), 16 bytes each:

| Record offset | Size | Field |
|---:|---:|---|
| 0 | 1 | policy_id; zero means unprovisioned and MUST reject |
| 1 | 1 | policy_flags: bit0 require_auth, bit1 allow_relay, bit2 can_establish_lock, bit3 can_override_lock; bits4..7 MUST be zero |
| 2 | 1 | lock_priority |
| 3 | 1 | max_tokens_per_min; zero means no mutations |
| 4 | 2 | dir_lease_ttl_s; provisioned policies require nonzero |
| 6 | 2 | lock_ttl_s; zero disables lock establishment |
| 8 | 8 | allowed_opcode_mask; bit N corresponds to opcode N, for 0..63 |

Record encoding is `>BBBBHHQ`. The 64-bit opcode mask is serialized most-significant byte first.

## Admission and authority semantics

1. A ctx_sel is a selector, never an authority grant. A zero policy_id rejects with `DROP_PREREQ_MISMATCH`.
2. A v1/unauthenticated frame is rejected when require_auth is set. Authentication status must come from the envelope/authentication layer, not from ctx_sel.
3. Effective opcode permission is `peer_cap_mask & rule.allowed_opcode_mask`; both sides must set the opcode bit.
4. `allow_relay` controls forwarding only; it does not grant local mutation or bypass opcode admission.
5. `max_tokens_per_min` is the per-peer mutation bucket capacity/refill rate. Zero is read-only. Receiver implementation must keep bucket state per authenticated peer; this schema does not prescribe persistence.
6. A lock requires all of: authenticated request, rule.can_establish_lock, peer.can_lock_board, and nonzero lock_ttl_s. Expiry is `now_ms >= expires_at_ms`.
7. While active, the lock owner may update. Another authenticated peer may update/clear only when both its rule.can_override_lock and peer.can_override_lock are true and its rule.lock_priority is greater than or equal to the active lock priority. Unauthenticated v1 frames are denied while a lock is active, including frames claiming the same sender ID.
8. Locks are volatile in this profile and clear on receiver reboot. A gateway must re-establish a lock using a newly authenticated request; a beacon is not implicitly trusted as an instruction.

## Integrity and limitations

BLAKE2s-32 detects accidental or stale body changes; it is not an authenticity mechanism. The complete file must be validated before use. Firmware should read big-endian fields explicitly rather than casting packed C structs. The Python reference parser/compiler and tests do not establish C99, JavaScript, ESP32, flash, or production security conformance.

## Tests

Run:

```sh
python -m unittest discover -s tests -p 'test_rules_bin.py' -v
```
