# CHIRP v2 canonical wire record

**Status:** RP13E project-local experimental format; not an external standard.

All integers are unsigned, big-endian. The record has a fixed field order, no
padding, and no trailing bytes. The transport/session layer must authenticate
the bytes and bind them to a peer session; a valid parse is not proof of
identity or authority.

| Field | Width | Meaning |
|---|---:|---|
| Magic | 4 | ASCII CHP2 |
| Schema version | 2 | 0x0002 |
| Kind | 1 | 1 advertise; 2 handshake request; 3 handshake response; 4 descriptor query; 5 descriptor reply; 6 rights notice; 7 standing notice |
| Flags | 1 | Bit 0 means target-node ID is present; all other bits reserved and must be zero |
| Context ID | 16 | Federation / exchange context |
| Sender node ID | 16 | Node identity reference |
| Target node ID | 0 or 16 | Present only when flag bit 0 is set |
| Nonce | 16 | Fresh nonzero exchange nonce |
| Dictionary epoch | 4 | Reference-dictionary version |
| Issued-at | 8 | Unix/monotonic-domain timestamp chosen by profile; clock domain must be specified by deployment |
| Expires-at | 8 | Same clock domain as issued-at; must be greater |
| Descriptor-ref count | 2 | Maximum 16 |
| Descriptor refs | count × 16 | Ordered list of opaque descriptor IDs |

Minimum size without target or descriptor refs is 78 bytes. Maximum size with
target and 16 references is 350 bytes. The codec rejects unsupported versions,
unknown kinds, reserved flags, truncated or trailing bytes, duplicate
descriptor references, zero required IDs/nonces, and invalid lifetime order.

## Golden vector

The unit test uses:
- context ID: 00000000000000000000000000000001
- sender node: 00000000000000000000000000000002
- target node: 00000000000000000000000000000003
- nonce: 04040404040404040404040404040404
- dictionary epoch: 01020304
- issued-at: 0102030405060708
- expires-at: 1112131415161718
- descriptor refs: IDs ending in 05 and 06

Canonical bytes (hex):

```text
434850320002010100000000000000000000000000000001000000000000000000000000000000020000000000000000000000000000000304040404040404040404040404040404010203040102030405060708111213141516171800020000000000000000000000000000000500000000000000000000000000000006
```

This codec serializes the CHIRP control record only. It does not serialize
identity descriptors, reverse references, rights, evidence, or credentials.
Those require separately versioned records and signatures. No wire record may
be interpreted as an automatic grant of runtime action authority or CHIRP
participation standing.
