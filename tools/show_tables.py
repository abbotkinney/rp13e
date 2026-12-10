#!/usr/bin/env python3
"""Build demo lookup tables and decode one 13-byte RP-13E frame.

These layouts are executable demo fixtures, not normative formats.
Run: python3 tools/show_tables.py
"""
import hashlib
import json
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "generated"
ANCHORS = [
    ("Venice Blvd", 339911000, -1184695000),
    ("Santa Monica Pier", 340092000, -1184976000),
    ("LAX T1", 339425000, -1184081000),
]
ATOMS = {
    1: "CLEAR_SKY", 2: "MARINE_FOG", 3: "SURF_4_6_FT",
    4: "GATEWAY_ONLINE", 5: "TRAFFIC_HEAVY",
}
VARIANTS = {
    0: {"header": "COASTAL REPORT", "condition": "atom:0",
        "detail": "atom:1", "status": "atom:2"}
}

def build_tables():
    # anchors.bin: repeated (lat_e7, lon_e7), signed int32 big-endian.
    anchors_bin = b"".join(struct.pack(">ii", lat, lon)
                           for _, lat, lon in ANCHORS)
    # atoms.bin: concatenated UTF-8; JSON index records ID/offset/byte length.
    atom_payload = bytearray()
    atom_index = {}
    for atom_id, value in ATOMS.items():
        encoded = value.encode("utf-8")
        atom_index[str(atom_id)] = {
            "offset": len(atom_payload), "length": len(encoded)
        }
        atom_payload.extend(encoded)
    (OUT / "atoms.index.json").write_text(
        json.dumps(atom_index, indent=2) + "\n", encoding="utf-8")
    # Provisional demo-only RPEX fixture: deterministic compact JSON bytes.
    tables_bin = (json.dumps(VARIANTS, sort_keys=True, separators=(",", ":"))
                  + "\n").encode("utf-8")
    return anchors_bin, bytes(atom_payload), tables_bin

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    anchors_bin, atoms_bin, tables_bin = build_tables()
    (OUT / "anchors.bin").write_bytes(anchors_bin)
    (OUT / "atoms.bin").write_bytes(atoms_bin)
    (OUT / "tables.bin").write_bytes(tables_bin)
    manifest = {
        "manifest_version": 1,
        "tables": {
            "anchors": {"file": "anchors.bin", "schema_version": 1,
                        "row_width": 8, "row_count": len(anchors_bin) // 8,
                        "byte_order": "big", "sha256": hashlib.sha256(anchors_bin).hexdigest(),
                        "fields": [{"name": "lat_e7", "offset": 0, "type": "i32"},
                                   {"name": "lon_e7", "offset": 4, "type": "i32"}]},
            "atoms": {"file": "atoms.bin", "encoding": "utf-8",
                      "sha256": hashlib.sha256(atoms_bin).hexdigest()},
            "expansion_rules": {"file": "tables.bin", "encoding": "json-demo-only",
                                "sha256": hashlib.sha256(tables_bin).hexdigest()}
        }
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\\n", encoding="utf-8")
    crc = zlib.crc32(anchors_bin) & 0xffffffff
    print(f"anchors.bin ({len(anchors_bin)} bytes) CRC-32: 0x{crc:08X}")
    print(f"anchors.bin hex: {anchors_bin.hex()}")
    print(f"atoms.bin ({len(atoms_bin)} bytes) hex: {atoms_bin.hex()}")
    print(f"tables.bin ({len(tables_bin)} bytes) hex: {tables_bin.hex()}")

    # opcode, host BE, page, slot, sentinel, dictionary version, packed 48-bit.
    variant, a0, a1, a2 = 0, 2, 3, 4
    packed = (variant << 42) | (a0 << 28) | (a1 << 14) | a2
    frame = (struct.pack(">BHBB", 0x23, 0x000A, 1, 1)
             + b"\xff\x02" + packed.to_bytes(6, "big"))
    assert len(frame) == 13
    assert frame.hex() == "23000a0101ff0200002000c004"
    print(f"13-byte frame: {frame.hex()}")

    _, host, page, input_slot = struct.unpack(">BHBB", frame[:5])
    assert frame[5:7] == b"\xff\x02"
    raw = int.from_bytes(frame[7:13], "big")
    v = (raw >> 42) & 0x3f
    ids = ((raw >> 28) & 0x3fff, (raw >> 14) & 0x3fff, raw & 0x3fff)
    rules = VARIANTS[v]
    rendered = [rules["header"], ATOMS[ids[0]], ATOMS[ids[1]], ATOMS[ids[2]]]
    print(f"Decoded Page (host={host}, page={page}, input_slot={input_slot}):")
    for slot, value in enumerate(rendered, 1):
        print(f"  Slot {slot}: {value}")

if __name__ == "__main__":
    main()
