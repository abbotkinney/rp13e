# CHIRP evidence and adapter-profile wire formats v1

**Status:** experimental RP13E project-local formats implemented in PR #23. These formats serialize evidence/profile data; they do not authenticate it or create authority.

## Common rules

All integers are unsigned big-endian. Records use exact lengths, fixed field order, no padding, and no trailing bytes. Unknown versions, reserved flags, invalid enum values, and invalid required fields are rejected. A decoded record is not a signed attestation, authenticated peer, authorization grant, or reward instruction.

## APF1 adapter profile, schema version 1

The record is exactly 37 bytes.

| Field | Width | Meaning |
|---|---:|---|
| Magic | 4 | ASCII `APF1` |
| Schema version | 2 | `0x0001` |
| Flags | 1 | Bit 0 fragmentation; bit 1 reassembly; bit 2 link ACK; bit 3 link retry; bit 4 duplicate filter; bit 5 streaming; bits 6–7 reserved |
| Adapter ID | 16 | Nonzero adapter identifier |
| Transport kind | 2 | Project-local transport kind |
| Maximum frame bytes | 4 | Nonzero frame ceiling |
| Maximum application payload bytes | 4 | Nonzero; cannot exceed frame ceiling |
| Maximum reassembly bytes | 4 | Required when reassembly is enabled |

The existing R-LINK v1 `max_payload_bytes` meaning is not redefined by this profile. APF1 uses its own explicit `max_application_payload_bytes` field.

## EVD1 contribution evidence, schema version 1

The record is exactly 148 bytes.

| Field | Width | Meaning |
|---|---:|---|
| Magic | 4 | ASCII `EVD1` |
| Schema version | 2 | `0x0001` |
| Evidence level | 1 | 1 self-claim; 2 neighbor receipt; 3 multi-relay; 4 destination receipt; 5 independently verifiable |
| Flags | 1 | Must be zero |
| Event ID | 16 | Nonzero event |
| Task ID | 16 | Nonzero task |
| Content digest | 32 | Nonzero digest |
| Subject ID | 16 | Nonzero contributing subject |
| Verifier ID | 16 | Nonzero verifier/reference |
| Policy version | 4 | Evidence policy version |
| Observed-at | 8 | Milliseconds in caller-defined clock domain |
| Evidence digest | 32 | Nonzero digest of the supporting evidence artifact |

A receipt proves only the event it describes. EVD1 does not verify a receipt signature, establish a global reputation score, issue service credits, or create FSC/FCV credentials.

## Tests

Golden vectors for DSC2 and RREF are in `descriptor_wire.rs`; APF1 and EVD1 golden vectors are pinned in `evidence_adapter_wire.rs` alongside round-trip, invalid-flag/enum, and exact-length regression tests. All encoders are deterministic and all decoders reject trailing bytes.

## Security boundary

No format here includes a signature or key identifier. Issuer trust, signature verification, anti-replay, session binding, durable revocation, and per-action authorization remain separate gates. Public enrollment and privileged radio operations remain closed.
