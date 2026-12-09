import assert from "node:assert/strict";
import fs from "node:fs";
import { siphash24LE } from "../siphash24.mjs";
const vectors = JSON.parse(fs.readFileSync("golden_vectors_siphash24.json", "utf8")).vectors;
for (const v of vectors) {
  const out = siphash24LE(Buffer.from(v.key_hex, "hex"), Buffer.from(v.message_hex, "hex"));
  assert.equal(Buffer.from(out).toString("hex"), v.output_le_hex, v.id);
  assert.equal(Buffer.from(out.slice(0, 3)).toString("hex"), v.tag24_hex, v.id + " tag24");
}
assert.throws(() => siphash24LE(Buffer.from("0102", "hex"), new Uint8Array()), RangeError);
console.log("SipHash-2-4 shared vectors passed");
