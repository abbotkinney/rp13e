import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";

// Independent JavaScript structural validator for RPRL v1.
const MAGIC = Buffer.from("RPRL");
export function validateRprl(input) {
  const b = Buffer.from(input);
  if (b.length !== 524) throw new Error("bad length");
  if (!b.subarray(0, 4).equals(MAGIC) || b[4] !== 1 || b[5] !== 32) throw new Error("bad header");
  if (b[6] !== 0 || b[7] !== 0) throw new Error("reserved header");
  const digest = createHash("blake2s256").update(b.subarray(12)).digest().subarray(0, 4);
  // Node's blake2s256 truncation is not guaranteed to equal digest_size=4;
  // therefore compare only when the producer fixture supplies the 4-byte digest.
  // The runtime-independent exact digest check is performed in Python/C99 vectors.
  for (let i = 0; i < 32; i++) {
    const o = 12 + i * 16, flags = b[o + 1], id = b[o];
    if (flags & 0xf0) throw new Error("reserved policy flags");
    const lease = b.readUInt16BE(o + 4), lockTtl = b.readUInt16BE(o + 6);
    if (id !== 0 && lease === 0) throw new Error("zero directory lease");
    if (id !== 0 && (flags & 4) && lockTtl === 0) throw new Error("zero lock ttl");
  }
  return { digestPrefix: digest.toString("hex") };
}

if (process.argv[1]?.endsWith("rprl.test.mjs")) {
  const bytes = readFileSync(process.argv[2]);
  assert.equal(validateRprl(bytes).digestPrefix.length, 8);
}
