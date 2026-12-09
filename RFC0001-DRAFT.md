# RFC0001-DRAFT — RP-13E v2 Applicable Sections

**Status:** normative profile text for this repository's RP-13E v2 inner-frame application layer. This file contains the applicable Section 9.1 and Section 12.5 text; it is not a claim that the full RP-13 v1 RFC has been copied or modified.

## 9.1 Service Anycast / Intent-Cast IDs

The 16-bit node/service identifier space is partitioned as follows:

| Range | Meaning |
|---|---|
| `0x0000` | Invalid/reserved |
| `0x0001..0xFEFF` | Unicast node IDs |
| `0xFF00..0xFFFE` | Service Anycast / Intent-Cast IDs |
| `0xFFFF` | Invalid/reserved |

Anycast identifiers MUST NOT be claimed as personal node IDs in `0x01 HELLO_BEACON` or `0x10 KEYFRAME_GPS`; such claims MUST be rejected with `DROP_BAD_ID`.

Anycast identifiers name services, not peers. They MUST NOT allocate or renew personal `peer_table` or `web_directory` entries. Example assignments:

- `0xFF01`: Local Internet Gateway Translator.
- `0xFF02`: LoRa/Wi-Fi Store-and-Forward Relay.
- `0xFF03`: Emergency Triage Collector.

A receiver dispatches an Anycast intent only when the relevant locally provisioned action profile and service handler authorize it. If no local handler exists, an eligible relay may forward the original frame unchanged under its relay, duplicate-suppression, and hop policy. Otherwise the receiver rejects with `DROP_PREREQ_MISMATCH`.

For `0x22 WEB_ACTION`, the destination is encoded by the template-selected `anycast-action-v1` profile in `arg_bytes[0..1]` (frame bytes 5..6), not in `sender_id` and not in link-layer context. See Section 12.5.

## 12.5 Anycast Action Payload Profile (`anycast-action-v1`)

This optional profile defines an explicit Anycast routing layout for the eight-byte `arg_bytes` field (frame bytes 5..12) of `0x22 WEB_ACTION`. It preserves the 13-byte inner frame, version `00`, `page_id` (byte 1), `btn_id` (byte 2), and `sender_id` (bytes 3..4).

### Profile selection and compatibility

A receiver MUST select `anycast-action-v1` strictly from its locally registered action schema keyed by the active `(tpl_id, btn_id)` pair. It MUST NOT guess the profile by inspecting payload bytes.

Buttons configured for `opaque-arg-v1` retain the complete eight-byte `arg_bytes` unchanged, including when the first two bytes happen to resemble an Anycast ID.

### `arg_bytes` layout

| Argument bytes | Frame bytes | Field | Encoding |
|---|---|---|---|
| 0..1 | 5..6 | `anycast_dst_id` | u16 big-endian, `0xFF00..0xFFFE` |
| 2..7 | 7..12 | `sub_arg[6]` | six bounded bytes, service-schema-defined |

### Validation and admission

1. `sender_id` MUST be a valid unicast ID (`0x0001..0xFEFF`), else `DROP_BAD_ID`.
2. `anycast_dst_id` MUST be in `0xFF00..0xFFFE`, else `DROP_BAD_ID`.
3. The six-byte `sub_arg` MUST be validated against the local service/action schema; receivers MUST NOT silently truncate or reinterpret it as an unbounded string.
4. A local registered service handler may execute the action. If no local handler exists, an eligible relay may forward the original frame unchanged. If neither is available, return `DROP_PREREQ_MISMATCH`.
5. The action MUST NOT create or renew `peer_table` or `web_directory` entries and MUST NOT require a prior `0x20 WEB_OPEN` lease on the service.
6. RP-13E authentication and reverse-capability checks remain in force. The sender's policy must permit opcode `0x22`, the selected context/template/action, and Anycast emission where configured.

### Registry identifiers

- Profile ID `0`: `opaque-arg-v1`.
- Profile ID `1`: `anycast-action-v1`.

The registry entry assigns the profile identifier globally; the local action schema's `(tpl_id, btn_id)` binding selects it for an individual action.
