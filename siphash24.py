"""Portable SipHash-2-4 reference; output is standard 8-byte little-endian."""
import struct

_MASK = 0xffffffffffffffff

def _rotl64(x, b):
    return ((x << b) | (x >> (64 - b))) & _MASK

def siphash24_le_bytes(key16: bytes, msg: bytes) -> bytes:
    if len(key16) != 16:
        raise ValueError("SipHash-2-4 requires a 16-byte key")
    k0, k1 = struct.unpack("<QQ", key16)
    v0 = 0x736f6d6570736575 ^ k0
    v1 = 0x646f72616e646f6d ^ k1
    v2 = 0x6c7967656e657261 ^ k0
    v3 = 0x7465646279746573 ^ k1

    def sipround():
        nonlocal v0, v1, v2, v3
        v0 = (v0 + v1) & _MASK; v1 = _rotl64(v1, 13) ^ v0; v0 = _rotl64(v0, 32)
        v2 = (v2 + v3) & _MASK; v3 = _rotl64(v3, 16) ^ v2
        v0 = (v0 + v3) & _MASK; v3 = _rotl64(v3, 21) ^ v0
        v2 = (v2 + v1) & _MASK; v1 = _rotl64(v1, 17) ^ v2; v2 = _rotl64(v2, 32)

    end = len(msg) & ~7
    for i in range(0, end, 8):
        m = struct.unpack("<Q", msg[i:i+8])[0]
        v3 ^= m; sipround(); sipround(); v0 ^= m
    last = (len(msg) & 0xff) << 56
    for i, b in enumerate(msg[end:]):
        last |= b << (8 * i)
    v3 ^= last; sipround(); sipround(); v0 ^= last
    v2 ^= 0xff
    sipround(); sipround(); sipround(); sipround()
    return struct.pack("<Q", (v0 ^ v1 ^ v2 ^ v3) & _MASK)
