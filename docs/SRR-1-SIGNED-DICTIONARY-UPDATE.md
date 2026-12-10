# SRR-1 signed dictionary distribution

## Signed envelope

| Field | Encoding | Validation |
|---|---|---|
| schema | UTF-8 | exact experimental schema |
| version | semantic version | explicit compatibility |
| sequence | u32 big-endian | strictly increasing |
| payload_length | u32 big-endian | exact bounded size |
| payload | canonical UTF-8 JSON | duplicate IDs rejected |
| digest | SHA-256 | recompute incrementally |
| signature | Ed25519 64 bytes | trusted provisioned key |

Signature input is sequence_be32 || payload_length_be32 || digest_32. Public key is provisioned out of band. Manifest cannot authorize its own signer, install code, handlers or opcodes.

## Portable storage format

The portable C engine uses a fixed 116-byte slot header: magic (4), sequence (4), payload length (4), digest (32), signature (64), payload CRC-32 (4), aligned commit word (4). Every integer is explicitly big-endian; no native C struct is persisted. Payload verification uses a streaming hash provider and 256-byte read chunks. The implementation writes only the inactive slot, flushes and verifies the staged data, then writes the commit marker last. A storage read error is fatal and must not be interpreted as an empty slot.

The host tests use deterministic test-only hash/signature stubs. They validate control flow and persistence semantics, not cryptographic security. The production ESP32 adapter must use vetted ESP-IDF cryptographic APIs; do not use the test stubs in firmware.

## Receiver state machine

| State | Operation | Success | Failure |
|---|---|---|---|
| IDLE | receive header | HEADER | discard |
| HEADER | schema/size/sequence checks | STREAM | reject |
| STREAM | write inactive slot + incremental hash | VERIFY | preserve active |
| VERIFY | digest + signature | READBACK | preserve active |
| READBACK | streaming read-back and CRC/digest comparison | COMMIT | preserve active |
| COMMIT | durable commit marker last | ACTIVE_NEW | boot chooses old |
| BOOT | validate both slots | highest valid sequence | safe/no dictionary |

## Threat controls

- Reject sequence replay/downgrade, oversized payloads, duplicate IDs, reserved ID 0 and malformed data.
- Protect monotonic sequence from flash rollback where hardware supports secure counters.
- Key rotation requires a separately authenticated trust-store update or threshold-signed transition; never self-authorize via manifest.
- Expiry requires trusted time and is not a substitute for sequence anti-replay.
- Dictionary membership and successful signature do not imply permission to execute.
- Only locally installed handlers may run after per-operation policy authorization.
- Audit signer key ID, sequence, digest, result and failure reason.
