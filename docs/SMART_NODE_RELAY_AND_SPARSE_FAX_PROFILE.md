# Smart-Node Relay and Sparse-Fax Profile

**Status:** design profile / implementation plan; not a wire-format amendment  
**Applies to:** RP-13 v1 concepts, experimental RP-13E x256 envelope, and L-Web resource-table proposals  
**Normative authority:** none yet. This document does not supersede the RP-13 or RP-13E specifications.  
**Compatibility rule:** preserve the 13-byte RP-13 base frame and the experimental 19-byte x256 envelope exactly as currently defined. Do not infer encryption: the x256 profile authenticates a cleartext inner frame with a 24-bit tag.

## 1. Purpose and status vocabulary

This profile collects relay, caching, sparse-fax, congestion, and radio-accounting ideas into one reviewable place without implying that proposed behavior already exists.

- **Implemented (research):** present in checked-in research code and covered by a local test or fixture.
- **Specified / documented:** described in a document, but not necessarily implemented.
- **Partial:** only a narrower mechanism exists.
- **Proposed:** design work only; no implementation claim.
- **Experimental:** isolated exploration; not an interoperable or production contract.
- **Not demonstrated:** no retained test or hardware evidence was located.

## 2. Capability inventory

| Capability | Status | Evidence / current scope | Profile treatment |
|---|---|---|---|
| 13-byte RP-13 base frame | Preserved baseline | RP-13 v1 frame contract | Do not change it here. |
| 19-byte cleartext-inner-plus-MAC envelope | Experimental implementation | `rp13e_x256.py`: 1-byte header, 2-byte counter, 13-byte inner frame, 3-byte BLAKE2s tag | Preserve exact layout; explicitly label experimental and 24-bit tag limitation. |
| Pre-MAC structural/policy triage | Implemented (research) | `decode_x256()` checks length, profile/mode, counter, opcode-specific sender ID, peer/key configuration, and context before `make_tag()` | Document exact order; add regression tests that cheap failures do not invoke MAC computation. |
| Replay protection / downgrade rejection | Implemented (research) | Counter is checked after valid MAC; protected peers reject legacy 13-byte frames | Preserve ordering and ensure replay state is durably committed before acknowledging in any future production adapter. |
| Compact opcodes | Partial / implemented research | Existing opcode handlers include `FAX_DELTA`, `WEB_ACTION`, and `WEB_PATCH_EX` concepts | Treat as bounded receiver-side operations, not arbitrary executable programs. |
| Bounded 64-way atom expansion | Implemented in RP-13 v1 research; RP-13E table work remains separate | Existing RP-13 research uses a 6-bit variant selector and bounded staged slot writes; RP-13E RPEX demo is provisional | Do not describe this as full 256-slice reconstruction. |
| Shared receiver-side dictionaries/tables | Specified / partial | Atom, anchor, template, manifest and RPEX concepts | Keep table format/version/CRC rules explicit; CRC is not cryptographic integrity. |
| Opportunistic cleartext caching / sniff-and-store | Proposed | L-Web proposes local object/cache/lease concepts; x256 decoder itself does not cache or forward | Cache only after authentication and separate authorization/freshness/provenance checks. |
| Selective MAC-gate triage | Implemented (research), policy extensions proposed | Cheap envelope, sender, peer and context checks precede MAC; no battery-aware scheduler | No unauthenticated payload may be exposed to application handlers or cache. |
| Latin-square slot folding / aliasing | Experimental / unimplemented in inspected runtime | No checked-in implementation or interoperability vectors established | Keep isolated from base decoding and normal routing until collision and reversibility proofs exist. |
| TTL, leases and expiry | Partial | Peer/page leases and expiry concepts exist; no generic per-hop decrement contract established here | Define hop limit separately from object lease/freshness. |
| Backpressure and Oscar congestion steering | Proposed | No queue-depth feedback controller or route-selection implementation established | Define measurable signals, hysteresis and safe fallback before implementation. |
| Delta-only updates | Partial / implemented narrow forms | `FAX_DELTA` XOR row changes and `WEB_PATCH_EX` slot patches | Add loss detection, baseline identity and resynchronization protocol. |
| Sparse fax reconstruction | Partial | Delta against shared framebuffer baseline | Avoid full-frame transfer when a valid baseline exists; recover explicitly after gaps. |
| Airtime / duty-cycle / SNR / energy receipts | Proposed / documented constraints | RP-13 radio guidance discusses airtime and regional constraints; complete measurement ledger not established | Report measurements as observations, not guarantees. |
| LoRa / beam-fax hardware validation | Not demonstrated | No complete calibrated link-budget, retry, packet-loss, or image-quality evidence established | Require controlled field measurements before performance claims. |

## 3. x256 receiver admission sequence

The current research decoder's ordering is:

1. Require exactly 19 octets.
2. Validate the experimental profile marker and cleartext-inner-plus-MAC mode bit.
3. Parse and reject reserved counter values.
4. Extract the 13-byte inner frame and resolve sender ID using the opcode-specific layout.
5. Reject invalid/reserved sender IDs.
6. Find the provisioned peer and validate its key/configuration fields.
7. Check that the selected context is allowed for that peer.
8. Compute the expected tag and compare it in constant time.
9. Reject counters that are not strictly newer than the peer's accepted counter.
10. Advance in-memory replay state and return the authenticated inner frame.

The implementation currently commits replay state in memory only. The code comments correctly require a future caller to persist replay state atomically with application effects before acknowledging. No application dispatch, durable replay store, relay rate limiter, or production key-management layer is implemented by this module.

### Relay security invariants (proposed)

- A relay must not cache, dispatch, or forward an inner frame as authenticated until the envelope passes authentication and replay checks.
- Authentication proves possession of the configured peer key for the envelope transcript. It does **not** by itself grant permission to serve every referenced object or resource.
- Before serving cached content, independently validate resource authorization, namespace/table scope, freshness or lease, provenance, and revocation state.
- Preserve the authenticated original bytes when forwarding. A relay that changes authenticated fields must create a newly authorized envelope under an explicitly defined protocol; it must not silently rewrite the sender's authenticated packet.
- Keep cache admission, cache serving, and cache eviction as distinct decisions.
- Do not expose a pre-MAC payload to application code. Cheap structural checks may reject early but are not authentication.
- Apply bounded queues and per-peer work limits before expensive processing, without allowing attacker-controlled unauthenticated identifiers to allocate unbounded state.

## 4. Cache and resource provenance model (proposed)

A cache entry should be keyed by a scoped resource identity, not by a bare compact handle:

`(namespace_id, table_id, generation, handle)`

Each entry should record at minimum:

- content digest and byte length;
- authenticated origin / provenance reference;
- authorizing policy or capability reference;
- table generation and schema/dictionary compatibility identifiers;
- creation and last-verification times;
- expiry / lease deadline;
- freshness class and whether stale serving is permitted;
- source peer and route observations;
- integrity-verification result.

A cache hit is eligible only if the resource scope matches, authorization remains valid, the entry is fresh (or explicitly allowed stale), and the content digest matches. A receiver-side MAC check is not a substitute for these resource checks.

## 5. TTL, leases, backpressure and Oscar telemetry (proposed)

Do not conflate these separate clocks and limits:

- **Hop limit:** bounds forwarding loops and maximum relay distance. Decrement once per forwarding hop; drop at zero.
- **Object lease:** bounds how long a peer/resource binding may be treated as live.
- **Cache freshness:** bounds how long cached content may be served without revalidation.
- **Queue deadline:** bounds how long a packet may wait before it is stale for its application purpose.

A future relay policy should expose queue depth, queue age, drop rate, retry rate, link quality, estimated airtime cost, battery/energy observations when available, and available forwarding capacity. Oscar may use these measurements to rank eligible routes, but route selection must be bounded and deterministic enough to test. Use hysteresis to avoid route flapping. Backpressure should shed low-priority/stale work before urgent traffic and must never bypass authentication or authorization.

The Independent Journalist ledger should record auditable observations and decisions (what was sent, when, over which link, estimated/measured airtime and energy, retries, and result). Distinguish measured values from estimates and include measurement source and uncertainty.

## 6. Sparse fax and recovery profile

The existing `FAX_DELTA` concept sends an XOR change against a shared framebuffer baseline. This is bandwidth-efficient only while sender and receiver agree on the same baseline and delta sequence.

A future sparse-fax profile should add:

- a baseline identifier or generation;
- monotonically increasing frame/delta sequence numbers;
- bounded region/row descriptors and payload lengths;
- integrity check for each independently recoverable unit;
- explicit acknowledgement or selective-repeat policy;
- gap detection and timeout behavior;
- a keyframe/full-refresh request path;
- receiver status indicating current baseline, last contiguous delta, and missing ranges.

**Recovery rule:** never apply a delta to an unknown or mismatched baseline. On a gap, reject dependent deltas or buffer only within a strict bound; request missing units when selective retransmission is supported. If the gap cannot be repaired, request a fresh baseline/keyframe and resume from that generation. Report degraded/incomplete output rather than silently presenting a corrupted image as complete.

Packet loss, duplicate delivery, reordering, and corrupted fragments must be tested independently. The profile does not define a new wire encoding for these fields yet.

## 7. Airtime, link budget and energy accounting

For LoRa and other constrained radio links, evaluate each transfer against the actual modem configuration and applicable regional rules. A useful measurement record includes:

- frequency, bandwidth, spreading factor, coding rate, transmit power and packet length;
- calculated airtime and the calculation/tool version;
- applicable duty-cycle or dwell-time budget and remaining headroom;
- RSSI and SNR observations at each receiver, with timestamp and radio source;
- retry count, duplicate count, loss estimate and end-to-end completion time;
- estimated energy per transmission/reception, method and uncertainty;
- payload useful-byte ratio and reconstructed-image quality/completeness.

Do not claim a link budget from RSSI alone. Record antenna, cable, orientation, obstruction, distance, environment, and calibration conditions where available. Keep airtime estimates separate from measured on-air timing. Enforce region-specific limits in the radio adapter; this document does not encode a universal duty-cycle value.

## 8. x256 expansion and opcode governance

- Treat opcodes as selectors for predefined, bounded receiver behavior—not as general-purpose programs.
- Keep expansion tables receiver-local and versioned. Validate format, declared lengths, bounds, compatibility fingerprints and resource limits before use.
- Preserve atomic expansion: stage every output, validate all outputs, then commit once; failure must leave application state unchanged.
- Keep the known 64-way selector distinct from the broader idea of 256-unit blocks/slices. No full x256 progressive reconstruction is claimed here.
- Latin-square slot folding is experimental until mapping uniqueness, collision behavior, inverse/recovery properties, cross-runtime vectors and worst-case bounds are demonstrated.
- Any expansion limit must be normative and enforced before allocation or mutation. Never truncate silently.

## 9. Test and acceptance plan

### Tests that can be run against the current research decoder

Run:

```sh
python -m unittest discover -s tests -p 'test_x256_runtime.py' -v
python -m unittest discover -s tests -p 'test_smart_node_profile_contract.py' -v
```

The profile-contract tests should prove the pre-MAC gate ordering by replacing `make_tag()` with a function that fails if called, then supplying malformed-header and disallowed-context packets. These are decoder regression tests only; they do not test relay caching, radio behavior, fax recovery, or hardware.

### Required future conformance tests

| Test group | Required cases | Acceptance condition |
|---|---|---|
| Admission ordering | bad length/header/counter/sender/peer/context; invalid tag; replay | Cheap rejects do not invoke MAC; invalid MAC does not advance replay state; replay is rejected after valid authentication. |
| Cache admission | forged packet, valid MAC but unauthorized resource, stale lease, revoked capability, digest mismatch | No ineligible object enters or leaves cache. |
| Cache provenance | same handle in different namespace/table/generation | No cross-scope aliasing or stale-generation serving. |
| Hop/lease limits | zero hop limit, expiry, renewal, loops, clock skew | Bounded forwarding; expired bindings are not treated as live. |
| Backpressure | queue saturation, stale packet, urgent vs routine traffic, route flapping | Bounded memory and stable priority behavior; authentication remains mandatory. |
| Sparse fax | lost, duplicated, reordered, corrupted delta; wrong baseline; missing range; keyframe recovery | No silent corruption; bounded recovery; exact reconstructed bytes after resync. |
| Airtime/link accounting | configuration matrix, packet sizes, weak/noisy links, retry paths | Reproducible calculations and separately identified measurements/estimates. |
| Energy receipts | measured vs estimated consumption, unavailable sensor | Provenance and uncertainty recorded; unavailable values are not fabricated. |
| Expansion governance | malformed table, oversized expansion, duplicate destinations, 64 variants, proposed 256 slices | Bounds enforced before commit; atomic failure; 256-slice mode remains disabled until separately specified. |
| Cross-runtime | Python, JS, C99, ESP32 | Shared normative vectors produce byte-identical outputs and matching status codes. |

### Current evidence boundary

The existing x256 runtime test suite covers the research decoder's valid envelope, replay rejection, context rejection, tampered-tag rejection, opcode-specific sender extraction, malformed length/header, and legacy downgrade behavior. It does not establish persistent replay safety, relay/cache authorization, L-Web reverse-pointer implementation, Latin-square folding, 256-slice reconstruction, fax recovery, LoRa airtime compliance, energy measurement, or hardware performance.

## 10. Source references

- [RP-13E x256 reference decoder](../rp13e_x256.py)
- [RP-13E x256 runtime tests](../tests/test_x256_runtime.py)
- [RP-13E interoperability status](INTEROPERABILITY.md)
- [x64/x256 density investigation](X64-X256-DENSITY-INVESTIGATION.md)
- [RP-13E table demo fixture](TABLE-DEMO-FIXTURE-V1.md)
- [RP-13 v1 resource-table proposal](https://github.com/abbotkinney/RP13/blob/proposal/lweb-resource-tables-v0.2/LWEB_TABLES_AND_RESOURCE_MODEL_PROPOSAL.md)
- [RP-13 v1 RFC draft](https://github.com/abbotkinney/RP13/blob/spec/lweb-resource-resolution-v0.1/RFC0001-DRAFT.md)

This document is an engineering profile and acceptance plan, not a claim that all listed capabilities exist.