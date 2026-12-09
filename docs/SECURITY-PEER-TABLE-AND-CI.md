# RP-13E Security Peer Table and CI Integration Decisions

**Status:** implementation contract; runtime patch and CI are not yet installed  
**Repository:** `abbotkinney/rp13e`

## 1. Fixed security-peer table with tombstones

Use a fixed 32-entry, statically allocated table and explicit three-state slots:

```c
#define RP13E_MAX_SEC_PEERS 32u
#define SEC_PEER_HASH_SHIFT 27u

typedef enum {
    RP13_SLOT_EMPTY = 0,      /* Never occupied; terminates a probe chain */
    RP13_SLOT_OCCUPIED = 1,   /* Contains a live peer record */
    RP13_SLOT_TOMBSTONE = 2   /* Deleted; probe chain MUST continue */
} rp13_slot_state_t;

typedef struct {
    uint16_t sender_id;
    uint8_t psk[32];
    uint32_t key_epoch;
    uint32_t table_hash;
    uint32_t dict_crc32;
    uint64_t allowed_opcode_mask;
    uint32_t allowed_ctx_mask;
    uint16_t last_rx_ctr;
    rp13_slot_state_t state;
    bool require_rp13e;
    bool can_emit_anycast;
} rp13e_peer_sec_t;

typedef struct {
    rp13e_peer_sec_t sec_peers[RP13E_MAX_SEC_PEERS];
    /* Other runtime state. */
} rp13_runtime_t;
```

The table size MUST remain a power of two. The initial bucket is:

```c
home = ((uint32_t)sender_id * 0x9E3779B9u) >> SEC_PEER_HASH_SHIFT;
idx = (home + probe) & (RP13E_MAX_SEC_PEERS - 1u);
```

This is expected O(1) lookup under a controlled load factor, with a hard worst-case bound of 32 probes. It does not guarantee one probe when keys collide.

### Registration

Registration MUST:
1. Reject null runtime/configuration pointers and non-unicast sender IDs.
2. Probe from the home bucket, remembering the first tombstone.
3. Continue past tombstones and occupied collisions until it finds the same sender ID, a true EMPTY slot, or exhausts all 32 slots.
4. Update an existing matching sender in place; do not create a duplicate behind a tombstone.
5. On EMPTY, insert into the earliest remembered tombstone, or into that EMPTY slot if none was seen.
6. If the full table was scanned, insert into the earliest remembered tombstone if one exists; otherwise report full.
7. Copy the configured record and then force its state to OCCUPIED. A caller-supplied state MUST NOT control table occupancy.

### Lookup

Lookup MUST reject non-unicast IDs before hashing, compare the complete 16-bit sender ID, continue through TOMBSTONE and occupied nonmatching slots, and terminate only on EMPTY or after 32 probes. A hash bucket or short hash hint is never an identity.

### Deletion and key erasure

Deletion MUST locate the exact sender using the same probe rules, erase its PSK and other secret material, clear stale metadata, and finally mark the slot TOMBSTONE. It MUST NOT mark a deleted slot EMPTY.

The implementation should use a platform-supported non-optimizable secure-zero primitive for key erasure where available. Plain `memset` may be optimized away when the compiler can prove the buffer is not subsequently read; if no secure-zero primitive exists, provide and test a project-local volatile wipe routine.

Unknown/corrupt slot-state values MUST fail closed; they must not be treated as EMPTY or OCCUPIED.

## 2. Page-directory deletion and lease expiry

If `rp13_page_t` supports explicit deletion, it needs the same EMPTY/OCCUPIED/TOMBSTONE discipline. `find_page()` must continue through tombstones and expired-but-occupied entries; it may stop only at a true EMPTY slot or after the table's fixed probe bound.

For `find_or_alloc_page()`, an expired lease is a reusable candidate, not proof that the key is absent later in the probe chain. Remember the first expired candidate and continue scanning for an existing `(node_id, page_id)` match until EMPTY or the full bound. Only then reuse the earliest eligible tombstone/expired candidate. This prevents duplicate directory entries behind deleted or expired slots.

If page deletion is not supported, document that constraint rather than adding tombstone states without a defined deletion lifecycle.

## 3. Anti-downgrade integration

For a legacy 13-byte v1 frame, extract the claimed origin sender ID using the normative v1 offsets, validate it as unicast, and look up that exact ID. If its record requires RP-13E, reject the legacy frame with the specified anti-downgrade result.

Never use the 5-bit home bucket as a sender ID or as proof of identity. Any hash hint may only narrow candidate selection; the complete sender ID must still be compared.

The RP-13E 19-byte envelope has been described as outer header + counter + 13-byte inner frame + tag. Since that inner frame contains its sender field, any claim that the envelope omits sender_id must be reconciled with the normative frame definition before implementation. Do not silently remove or relocate it.

## 4. Required hash-table tests

- First-probe lookup for an uncontended home bucket.
- Deliberate home-bucket collision and successful later-probe lookup.
- Deletion of the earlier collision-chain entry; later entry remains findable through the tombstone.
- Reinsertion reuses the earliest tombstone but first checks for an existing duplicate later in the chain.
- Duplicate registration updates in place.
- Lookup stops at true EMPTY, but never at TOMBSTONE.
- Invalid IDs `0x0000`, `0xFFFF`, and Anycast-range IDs are rejected.
- Full-table insertion fails; full table with tombstone permits insertion after a complete duplicate check.
- Invalid slot-state values fail closed.
- PSK erasure is verified by a testable wipe routine.
- Legacy downgrade rejection for protected peers and defined behavior for unprotected peers.

A one-probe assertion is valid only for a vector whose home bucket is uncontended.

## 5. CI integration contract

The desired RP-13E-local CI gate must:
1. Check out RP-13E only.
2. Set up Python 3.11 and Node.js 20.
3. Regenerate RP-13E registry bindings and binary/ROM assets.
4. Fail on generated-file drift.
5. Run RP-13E Python, JS, and C99 conformance vectors.
6. Compile the ESP32 target using the repository's pinned PlatformIO configuration.
7. Retain build/test evidence.

Do not invoke scripts or targets before they exist. The proposed workflow references `tools/gen_registry_bindings.py`, `pack_bundle.py`, `test_conformance.py`, `test_unified_conformance.py`, `test_conformance.mjs`, `make test-c`, and `pio run -e esp32dev`; these files/configurations are not currently present in RP-13E, so installing that workflow now would create a knowingly failing CI pipeline.

## 6. Cross-repository v1 + v2 parity

RP-13 v1 and RP-13E v2 remain separate repositories and wire contracts. Each owns its own workflow. Shared semantic fixtures may be versioned independently only when each fixture declares its protocol/profile. RP-13E authentication and security-peer policy must never be applied to v1.

A later umbrella parity workflow may check out both repositories and compare only explicitly shared, versioned fixture sets. It must not merge source trees or generated protocol headers. Cross-repository checkout requires an explicit supported authentication arrangement.

## 7. Acceptance status

- Tombstone-aware hash-table design: specified, not implemented.
- RP-13E runtime integration: not present in this repository.
- Collision, deletion, reinsertion, secure-wipe, and anti-downgrade tests: not present.
- RP-13E CI workflow: deferred until invoked scripts and build targets exist.
- RP-13 v1 CI: remains owned by the RP-13 repository.
