# SRR-1 signed dictionary distribution

## Signed envelope

| Field | Encoding | Validation |
|---|---|---|
| schema | UTF-8 | exact experimental schema |
| version | semantic version | explicit compatibility |
| sequence | u32 BE | strictly increasing |
| payload_length | u32 BE | exact bounded size |
| payload | canonical UTF-8 JSON | duplicate IDs rejected |
| digest | SHA-256 | recompute locally |
| signature | Ed25519 64 bytes | trusted provisioned key |

Signature input: sequence_be32 || payload_length_be32 || digest_32. Public key is provisioned out of band. Manifest cannot authorize its own signer, install code, handlers or opcodes.

## Receiver state machine

| State | Operation | Success | Failure |
|---|---|---|---|
| IDLE | receive header | HEADER | discard |
| HEADER | schema/size/sequence checks | STREAM | reject |
| STREAM | write inactive slot + hash | VERIFY | erase staging |
| VERIFY | digest + signature | READBACK | preserve active |
| READBACK | reread and compare | COMMIT | preserve active |
| COMMIT | commit marker last | ACTIVE_NEW | boot chooses old |
| BOOT | validate both slots | highest valid sequence | safe/no dictionary |

## Threat controls

- Reject sequence replay/downgrade, oversized payloads, duplicate IDs, reserved ID 0 and malformed data.
- Protect monotonic sequence from flash rollback where hardware supports secure counters.
- Key rotation requires separately authenticated trust-store update or threshold-signed transition; never self-authorize via manifest.
- Expiry requires trusted time and is not a substitute for sequence anti-replay.
- Dictionary membership and successful signature do not imply permission to execute.
- Only locally installed handlers may run after per-operation policy authorization.
- Audit signer key ID, sequence, digest, result and failure reason.
