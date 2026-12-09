// Portable SipHash-2-4. Returns the standard 8-byte little-endian output.
const MASK = (1n << 64n) - 1n;
const rotl = (x, n) => ((x << BigInt(n)) | (x >> BigInt(64 - n))) & MASK;
const readLE64 = (a, off) => a.slice(off, off + 8).reduce((v, b, i) => v | (BigInt(b) << BigInt(8 * i)), 0n);

export function siphash24LE(key, message) {
  const k = key instanceof Uint8Array ? key : Uint8Array.from(key);
  const m = message instanceof Uint8Array ? message : Uint8Array.from(message);
  if (k.length !== 16) throw new RangeError("SipHash-2-4 requires a 16-byte key");
  const k0 = readLE64(k, 0), k1 = readLE64(k, 8);
  let v0 = 0x736f6d6570736575n ^ k0, v1 = 0x646f72616e646f6dn ^ k1;
  let v2 = 0x6c7967656e657261n ^ k0, v3 = 0x7465646279746573n ^ k1;
  const round = () => {
    v0 = (v0 + v1) & MASK; v1 = rotl(v1, 13) ^ v0; v0 = rotl(v0, 32);
    v2 = (v2 + v3) & MASK; v3 = rotl(v3, 16) ^ v2;
    v0 = (v0 + v3) & MASK; v3 = rotl(v3, 21) ^ v0;
    v2 = (v2 + v1) & MASK; v1 = rotl(v1, 17) ^ v2; v2 = rotl(v2, 32);
  };
  const end = m.length & ~7;
  for (let i = 0; i < end; i += 8) {
    const x = readLE64(m, i); v3 ^= x; round(); round(); v0 ^= x;
  }
  let last = BigInt(m.length & 0xff) << 56n;
  for (let i = end; i < m.length; i++) last |= BigInt(m[i]) << BigInt(8 * (i - end));
  v3 ^= last; round(); round(); v0 ^= last; v2 ^= 0xffn;
  round(); round(); round(); round();
  let h = (v0 ^ v1 ^ v2 ^ v3) & MASK;
  const out = new Uint8Array(8);
  for (let i = 0; i < 8; i++) out[i] = Number((h >> BigInt(8 * i)) & 0xffn);
  return out;
}
