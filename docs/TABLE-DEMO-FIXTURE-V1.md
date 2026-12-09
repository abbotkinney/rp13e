# RP-13 Table Demo Fixture v1

**Status: executable demonstration; not a normative binary-format specification.**

Run `python3 tools/show_tables.py` from the repository root. The standard-library
script writes demo binary artifacts under `generated/` and decodes one 13-byte
`0x23 WEB_PATCH_EX` frame. Generated binaries are build outputs, not committed
source-of-truth fixtures.

## Spatial anchors

`anchors.bin` consists of consecutive signed int32 big-endian pairs:
`lat_e7`, then `lon_e7`, with no header.

| Index | Label | lat_e7 | lon_e7 |
|---:|---|---:|---:|
| 0 | Abbot Kinney & Venice Blvd (LA) | 339911000 | -1184695000 |
| 1 | Santa Monica Pier | 340092000 | -1184976000 |
| 2 | LAX Terminal 1 | 339425000 | -1184081000 |

For those decimal coordinates, the 24 bytes are:

```
1442a158b962fd28 14456460b95eb380 143b36e8b96c5b98
```

CRC-32/IEEE over all 24 bytes is `0xB3C4C88A`. The earlier supplied hex rows
and CRC did not match the decimal coordinates; this fixture treats the decimal
coordinates as authoritative.

## Phrase atoms

`atoms.bin` concatenates UTF-8 values in ascending ID order.
`generated/atoms.index.json` records each ID's byte offset and byte length.

| ID | Offset | Length | UTF-8 value |
|---:|---:|---:|---|
| 1 | 0 | 9 | CLEAR_SKY |
| 2 | 9 | 10 | MARINE_FOG |
| 3 | 19 | 11 | SURF_4_6_FT |
| 4 | 30 | 14 | GATEWAY_ONLINE |
| 5 | 44 | 13 | TRAFFIC_HEAVY |

Lengths are UTF-8 byte counts. Several lengths and offsets in the initial
proposal were one byte too large.

## Expansion table

For this first executable fixture, `tables.bin` is deterministic compact
UTF-8 JSON describing variant 0. This is explicitly a demo encoding, not a
final RPEX binary format. The normative RPEX record layout, byte order,
ordering, and integrity coverage still need to be specified before freezing
interoperable binary fixtures.

## Corrected 13-byte frame

The corrected frame for variant 0 and atom IDs (2, 3, 4) is:

```
23 00 0A 01 01 FF 02 00 00 20 00 C0 04
```

The earlier sample ending in `00 00 80 00 C0 04` decodes to atom IDs
(8, 3, 4), not (2, 3, 4), and atom ID 8 is absent from this dictionary.

Expected local expansion:
1. COASTAL REPORT
2. MARINE_FOG
3. SURF_4_6_FT
4. GATEWAY_ONLINE

The script asserts the exact frame bytes before decoding. This verifies this
demo's pack/lookup path only; it does not prove full RP-13E receiver
conformance or cross-runtime parity.
