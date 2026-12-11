# R-LINK Deterministic Envelope v1

**Status:** proposed specification; not a ratified wire change or production security profile.

## 1. Decision

R-LINK Core owns the canonical logical message envelope and codec contract. It does NOT add a second mandatory header to every RP13 packet.

For the smallest RP13 nodes, the existing 13-byte RP13 frame remains the compact application representation. RP13E's existing 19-byte x256 wrapper remains a separate experimental authenticated transport profile. R-LINK maps the canonical message into those existing formats through opcode/profile-specific adapters.

Deterministic means the canonical application representation and its 13-byte inner frame are byte-identical for the same inputs, schema/profile version, dictionary version and local table contents. The final authenticated RP13E packet is intentionally NOT byte-identical across sends: its replay counter and authentication tag change. This is required.

## 2. CBOR decision

Use RFC 8949 deterministic CBOR for control-plane records where extensibility is valuable: enrollment requests, signed admission receipts, machine interview reports, capability evidence, registry snapshots and LWeb/gateway messages not constrained to the 13-byte radio payload.

Do not require general-purpose CBOR in the RP13 13-byte packet path. The RP13/RP13E packet codec uses fixed-width fields, registered numeric identifiers and bounded opcode-specific payloads. A CBOR object may be converted into a compact registered application semantic before transmission.

## 3. Layer ownership

| Layer | Owns | Does not own |
|---|---|---|
| RP13 | Existing 13-byte v1 frame, original opcode meanings, receiver-side lookup semantics | Authentication, enrollment, relay authority |
| RP13E | Existing 13-byte inner frame plus selected outer security/profile contract | Application policy or transport selection |
| R-LINK Core | Canonical logical envelope, deterministic codec, dictionaries, routing metadata, adapter mapping and conformance vectors | A second MAC/channel-access authority |
| Transport adapter | MTU, framing, channel-access owner, fragmentation/reliability facts | Reinterpreting application semantics |
| LWeb | User/application API, identity workflow UI, capability presentation | Radio-byte serialization or radio key custody |

## 4. Existing compact wire layouts

### RP13 v1

- Exactly 13 bytes.
- Existing opcode and field layouts remain owned by the RP13 repository SPEC.md.
- RP13 v1 currently has no authentication, encryption, integrity check, acknowledgement or retransmission. Treat it as untrusted/legacy unless protected by a separately authenticated trusted transport.
- Do not change its bytes, opcode meanings, pointer tables or generated anchors as part of this R-LINK work.

### RP13E x256 experimental wrapper

The checked-in Python reference decoder currently defines 19 bytes:

| Offset | Size | Field | Meaning |
|---:|---:|---|---|
| 0 | 1 | outer_hdr | x256 profile marker and 5-bit context selector |
| 1 | 2 | counter | big-endian monotonic replay counter |
| 3 | 13 | inner_frame | unchanged RP13-format application frame |
| 16 | 3 | tag | keyed BLAKE2s tag, 24 bits |

This is an experimental reference profile, not a production cryptographic standard. Its 24-bit tag is too short to serve as the security basis for semi-public enrollment. Do not enable public/semi-public admission based solely on this profile. A stronger authenticated-encryption profile, persistent replay state, key lifecycle and independent review are release gates.

The current reference MAC transcript also binds key epoch, table hash, dictionary CRC, outer header, counter and inner frame. Implementations must use the exact versioned transcript and test vectors; they must not improvise a different one.

## 5. Canonical logical envelope

The logical envelope is a typed record, not an extra packet header:

| Field | Canonical form | On constrained RP13 path |
|---|---|---|
| profile | registered u8 profile ID | selected by adapter / local profile |
| message_kind | registered u8 semantic ID | mapped to existing opcode or explicitly new profile |
| source | registered node ID | opcode-defined sender field |
| destination | registered node/service ID | opcode-defined destination or local routing metadata |
| sequence | unsigned integer | RP13E replay counter for security; do not duplicate unnecessarily |
| schema_id | registered u16 or dictionary ID | local registry lookup; transmit only when profile requires |
| dictionary_epoch | registered compact epoch/fingerprint | compatibility check against installed tables |
| payload | bounded bytes or registered atoms | opcode-specific bytes / RP13 reverse pointers |
| provenance | local evidence reference | gateway/control plane; not repeated in every tiny packet |

No field may be inferred from an unrelated byte offset. The selected opcode/profile defines the mapping. Reserved values MUST be rejected, not silently reinterpreted. New multi-byte fields are big-endian unless a separately versioned profile says otherwise.

## 6. Determinism rules

1. Registry identifiers are assigned by a versioned registry; they are not allocated opportunistically at runtime.
2. Table/dictionary entries have canonical ordering and an explicit version/fingerprint.
3. Integers use the width and byte order defined by the selected profile.
4. Optional fields have one canonical absent representation.
5. Unknown IDs, out-of-range values, malformed lengths and noncanonical encodings fail closed.
6. Encoders must not truncate strings, coordinates, counters or payloads.
7. A receiver reconstructs from its matching registry/table version and verifies exact equality against the source representation in conformance tests.
8. Hash/CRC fingerprints are compatibility/error-detection aids, not authentication.
9. The security wrapper adds fresh anti-replay state and an authentication tag after canonical encoding. It is expected to vary between transmissions.

## 7. Compatibility and version negotiation

- Existing RP13 v1 frames remain unchanged and continue through the RP13 compatibility adapter.
- Existing RP13E 19-byte x256 packets remain recognizable only under their explicit experimental profile; no profile guessing from payload bytes.
- New semantics use a new registered message/profile ID or a versioned opcode-specific schema. Never repurpose an existing opcode.
- A peer provisioned with require_rp13e=true MUST reject raw RP13 v1 frames from that peer (anti-downgrade).
- RP13 v1 has no security peer table; RP13E security policy must not be retrofitted into RP13 v1 implicitly.
- An adapter that cannot preserve the full frame must reject or explicitly negotiate a supported transform. It must not silently truncate.

## 8. Conformance artifacts

Each release must include canonical logical-message fixtures, exact 13-byte RP13 inner-frame vectors for every supported mapping, exact RP13E wrapper vectors including changed counters and tag rejection cases, independent Python/JavaScript/Rust/C/C++ comparisons where runtimes exist, malformed/unknown-ID/wrong-dictionary/tamper/replay/downgrade/boundary vectors, and evidence identifying which tests actually ran.

## 9. Security caveat

The existing x256 24-bit keyed tag is experimental and does not provide encryption. Do not represent it as equivalent to a modern AEAD profile. Production semi-public enrollment requires a separately specified, reviewed cryptographic profile with key agreement, KDF, authenticated encryption or a sufficiently strong MAC, nonce/counter uniqueness, durable replay protection, rotation and revocation. The smallest RP13 frame is not itself a security boundary.
