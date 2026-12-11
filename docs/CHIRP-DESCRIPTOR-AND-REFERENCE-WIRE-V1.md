# CHIRP identity descriptor and reverse-reference wire formats v1

**Status:** experimental RP13E project-local formats implemented in PR #23. These are not external standards and are not authenticated envelopes.

## Common rules

- All integers are unsigned big-endian.
- Records have fixed field order, exact lengths, and no padding or trailing bytes.
- Unknown schema versions, enum values, reserved flag bits, malformed UTF-8, and invalid required identifiers are rejected.
- Parsing and canonical re-encoding do not authenticate the issuer, prove identity, grant rights, or authorize a transport action.
- Callers must authenticate the exact bytes and bind them to an authenticated session transcript.

## DSC2 identity descriptor, schema version 1

| Field | Width | Meaning |
|---|---:|---|
| Magic | 4 | ASCII `DSC2` |
| Schema version | 2 | `0x0001` |
| Identity kind | 1 | 1 node; 2 device; 3 interface; 4 service; 5 point; 6 content; 7 issuer |
| Flags | 1 | Bit 0 digest present; bit 1 retrieval locator present; bit 2 revoked marker; all other bits reserved |
| Descriptor ID | 16 | Nonzero descriptor identifier |
| Subject node ID | 16 | Nonzero subject node |
| Issuer ID | 16 | Nonzero issuer reference |
| Descriptor version | 4 | Unsigned version |
| Issued-at | 8 | Milliseconds in caller-defined clock domain |
| Expires-at | 8 | Same clock domain; must exceed issued-at |
| Content digest | 0 or 32 | Present when bit 0 is set; mandatory for content kind |
| Locator length | 2 | 0–1024 UTF-8 bytes |
| Locator | length | Retrieval hint only; never content identity |

The locator length is always present. If the locator flag is clear, its length must be zero. If the flag is set, the length must be nonzero. Content descriptors require a digest even if a locator is present. The revoked marker is a data flag, not a cryptographic revocation proof or durable tombstone.

## RREF typed reverse reference, schema version 1

| Field | Width | Meaning |
|---|---:|---|
| Magic | 4 | ASCII `RREF` |
| Schema version | 2 | `0x0001` |
| Relation | 1 | 1 parent; 2 previous; 3 next; 4 reply-to; 5 callback; 6 return-via; 7 predecessor; 8 successor; 9 content; 10 manifest; 11 cached-copy; 12 supersedes; 13 revokes; 14 evidence-for; 15 route-via; 16 peer-of; 17 introduced-by |
| Flags | 1 | Bit 0 revoked marker; all other bits reserved |
| Reference ID | 16 | Nonzero relation-record ID |
| Source ID | 16 | Nonzero source object |
| Target ID | 16 | Nonzero target object |
| Context ID | 16 | Nonzero federation/exchange context |
| Issuer ID | 16 | Nonzero issuer reference |
| Dictionary epoch | 4 | Reference dictionary version |
| Issued-at | 8 | Milliseconds in caller-defined clock domain |
| Expires-at | 8 | Same clock domain; must exceed issued-at |

RREF is exactly 108 bytes. A decoded reference is not automatically inserted into the in-memory registry. Registry context/epoch checks, expiry, tombstones, and issuer authentication remain separate.

## Golden vectors and tests

The implementation pins DSC2 and RREF golden byte vectors in `rlink/federation-core/src/descriptor_wire.rs`. Tests cover round-trip and deterministic re-encoding, missing content digest, unknown/reserved flags, trailing bytes, and unknown relation values.

## Not implemented by these codecs

- Signature generation or verification, authenticated session binding, encryption, key rotation, or trusted issuer-key discovery.
- Durable/distributed descriptor or revocation storage.
- Canonical evidence or adapter-profile encodings.
- Network transport, fragmentation, routing, custody, or action authorization.

Public enrollment, privileged radio operations, relay authority, and credit/reward issuance remain closed.
