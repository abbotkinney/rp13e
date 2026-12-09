# RP-13E Security Peer Table and CI Integration Decisions

**Status:** implementation contract; runtime patch and CI are not yet installed  
**Repository:** `abbotkinney/rp13e`

## 1. Fixed security-peer table

RP-13E should use a fixed 32-entry, statically allocated security-peer table:

```c
#define RP13E_MAX_SEC_PEERS 32u
#define SEC_PEER_HASH_SHIFT 27u

typedef struct {
    bool active;
    uint16_t sender_id;
    /* Existing key, epoch, replay, and anti-downgrade fields remain here. */
} rp13e_peer_sec_t;

typedef struct {
    rp13e_peer_sec_t sec_peers[RP13E_MAX_SEC_PEERS];
    /* Other runtime state. */
} rp13_runtime_t;
```

The home bucket is:

```c
idx = ((uint32_t)sender_id * 0x9E3779B9u) >> 27;
```

The hash is a bucket selector, not a collision-free mapping. Lookup and insertion MUST use the same bounded linear-probe sequence:

```c
idx = (home + probe) & (RP13E_MAX_SEC_PEERS - 1u);
```

At most 32 slots are inspected. An empty slot terminates lookup only if entries are never deleted, or if deletion preserves probe chains with tombstones. If peer removal is implemented, a plain inactive slot MUST NOT be used as an empty terminator after a collision chain has been formed.

Registration MUST:
- reject null arguments and non-unicast sender IDs;
- update an existing matching sender entry rather than create a duplicate;
- use the first valid insertion slot in the probe sequence;
- set `active` only after the record has been copied/validated;
- fail explicitly when all 32 slots are occupied.

Lookup MUST:
- reject non-unicast IDs before hashing;
- compare the full 16-bit sender ID after selecting candidate slots;
- never treat the 5-bit home-bucket index as a peer identity;
- return a match only when `active` is true and the full ID matches.

The claim is bounded lookup with a maximum of 32 probes, not guaranteed one-probe lookup. A peer whose home bucket is empty is found/rejected in one probe; collisions require additional probes. Load factor and collision tests must be included in conformance.

## 2. Anti-downgrade integration

For a legacy 13-byte v1 frame, the runtime must extract the claimed origin sender ID using the normative v1 byte offsets, validate that it is a unicast ID, and look up that exact ID in the security-peer table. If the matching record requires RP-13E, reject the legacy frame with the specified authentication/anti-downgrade result.

Do not use the 5-bit hash bucket as a sender identifier or as proof of identity. A hash hint may narrow candidates only if the full sender ID is subsequently authenticated and compared.

The currently documented RP-13E 19-byte envelope consists of an outer header, counter, 13-byte inner frame, and tag. Since the inner frame retains its sender field, any proposal that says the envelope omits sender_id must be reconciled against the actual normative frame definition before implementation. Do not silently remove or relocate that field.

## 3. Required tests for the hash table

The implementation must include:
- first-probe lookup for an uncontended home bucket;
- deliberate home-bucket collision and successful later-probe lookup;
- lookup termination at a genuinely empty slot;
- duplicate registration updating the existing entry;
- rejection of IDs 0x0000, 0xFFFF, and Anycast-range IDs;
- full-table insertion failure;
- collision-chain correctness after any supported removal operation;
- legacy downgrade rejection for a protected sender;
- legacy acceptance behavior for an unprotected sender, as defined by the protocol.

A test may report a one-probe result only for a vector whose home bucket is actually uncontended.

## 4. CI integration contract

The desired CI gate is a repository-local RP-13E workflow that:
1. checks out RP-13E only;
2. sets up Python 3.11 and Node.js 20;
3. regenerates RP-13E registry bindings and binary/ROM assets;
4. fails on generated-file drift;
5. runs RP-13E Python, JS, and C99 conformance vectors;
6. compiles the ESP32 target using the repository's pinned PlatformIO configuration;
7. uploads or retains build/test evidence.

A workflow must not invoke scripts or targets until they exist. The supplied proposed commands reference `tools/gen_registry_bindings.py`, `pack_bundle.py`, `test_conformance.py`, `test_unified_conformance.py`, `test_conformance.mjs`, `make test-c`, and `pio run -e esp32dev`; these files/configurations are not currently present in the RP-13E repository, so adding that workflow now would create a knowingly failing CI pipeline.

## 5. Cross-repository v1 + v2 parity

RP-13 v1 and RP-13E v2 remain separate repositories and separate wire contracts. Each repository should own and run its own workflow. Shared semantic fixtures may be copied or versioned independently only when a fixture explicitly declares the protocol/profile it targets. RP-13E authentication, security-peer policy, and v2 envelope behavior must never be applied to v1.

A later umbrella parity workflow may check out both repositories and compare only explicitly shared, versioned fixture sets. It must not combine their source trees or generated protocol headers. Cross-repository checkout also requires an explicit, supported authentication arrangement; do not assume public source visibility grants write access or secrets.

## 6. Acceptance status

- Hash-table design: specified, not implemented.
- RP-13E runtime integration: not present in this repository.
- Collision and anti-downgrade tests: not present.
- RP-13E CI workflow: deferred until its invoked scripts and build targets exist.
- RP-13 v1 CI: remains owned by the RP-13 repository.
