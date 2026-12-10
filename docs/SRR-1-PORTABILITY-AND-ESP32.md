# SRR-1 portability and ESP32 profile

Status: C99 and JavaScript host implementations are reference implementations. ESP32 behavior remains unverified until built and run on a named board.

## Instruction ABI

| Offset | Width | Field | Rule |
|---:|---:|---|---|
| 0 | 1 | opcode u8 | 0x00..0x3F |
| 1 | 2 | sensor ID u16 BE | 1..65535 |
| 3 | 1 | comparison | 0..5 |
| 4 | 2 | threshold i16 BE | signed |
| 6 | 2 | action ID u16 BE | 1..65535 |
| **Total** | **8** | | |

The JSON golden-vector file is normative for encoding. This is not a replacement for the 13-byte RP13 frame or x256 envelope.

## ESP32 memory tiers

| Tier | Contents | Medium | RAM strategy | Persistence |
|---|---|---|---|---|
| L0 | current instruction + hottest definitions | SRAM | fixed working set | none |
| L1 | index pages | SRAM | bounded LRU, 16–64 entries initially | rebuildable |
| L2 | active manifest | encrypted flash/NVS partition | stream/page | signed snapshot |
| L3 | previous known-good manifest | second flash slot | header only | rollback-safe |
| L4 | optional archive | SD/external flash | none | append-only |

## Initial budget to measure, not assume

| Resource | Starting envelope | Measurement |
|---|---:|---|
| hot definitions | 32–128 | heap watermark |
| index page | 1–4 KiB | p95 lookup latency |
| streaming buffer | 128–512 B | peak allocation |
| parser stack | 2–4 KiB | stack high-water mark |
| cache | 16–64 entries | hit ratio/evictions |
| flash | two manifest slots | partition sizing/endurance |

These are engineering starting points, not measured capacity claims. ESP32 variants and board flash differ.

## Atomic persistence sequence

1. Verify schema, bounded size and strictly increasing sequence.
2. Stream payload into inactive slot while hashing.
3. Verify SHA-256 and Ed25519 signature over sequence_be32 || payload_length_be32 || digest.
4. Flush and read back; recompute digest and CRC.
5. Write commit marker last; flush.
6. On boot choose highest sequence whose marker, CRC, digest and signature all validate.
7. Retain old slot until new slot survives reboot.

C storage API uses platform callbacks and requires platform SHA-256 and Ed25519 providers. Do not ship a home-grown signature implementation. Keep trust anchors outside the manifest, protected by firmware/secure boot or secure element. Anti-rollback sequence storage must itself resist rollback. Flash encryption and secure boot depend on threat model.

## Limitations

The portable C journal uses a bounded 64 KiB verification staging buffer; reduce or stream this according to the selected board's RAM budget before ESP32 integration. The C header layout is local storage metadata, not a cross-platform wire format. No physical board test, flash power-cut test, firmware deploy or live federation is claimed.
