import assert from "node:assert/strict";
import fs from "node:fs";

const HEADER = 12;
const RECORD = 8;
const MAX = 1024;

export function validateRpfs(buf, { installedVariants, primitiveIds }) {
  if (!(buf instanceof Uint8Array) || buf.byteLength < HEADER) return false;
  if (String.fromCharCode(...buf.subarray(0, 4)) !== "RPFS") return false;
  if (buf[4] !== 1 || buf[5] !== 0) return false;
  const count = (buf[6] << 8) | buf[7];
  if (count < 1 || count > MAX || buf.byteLength !== HEADER + count * RECORD) return false;
  const variants = new Set(installedVariants);
  const actions = new Set(primitiveIds);
  let prevState = -1, prevEvent = -1;
  for (let i = 0; i < count; i++) {
    const off = HEADER + i * RECORD;
    const state = buf[off], event = buf[off + 1], variant = buf[off + 3];
    const action = (buf[off + 4] << 8) | buf[off + 5];
    if (i && (state < prevState || (state === prevState && event <= prevEvent))) return false;
    if (!variants.has(variant)) return false;
    if (action !== 0 && !actions.has(action)) return false;
    prevState = state; prevEvent = event;
  }
  return true;
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  const path = process.argv[2];
  assert.ok(path, "usage: node tests-js/rpfs.test.mjs <fsm.bin>");
  const raw = fs.readFileSync(path);
  const blob = new Uint8Array(raw);
  const registry = { installedVariants: [0, 1, 128], primitiveIds: [1] };
  assert.equal(validateRpfs(blob, registry), true);
  const badReserved = blob.slice(); badReserved[5] = 1;
  assert.equal(validateRpfs(badReserved, registry), false);
  const badVariant = blob.slice(); badVariant[HEADER + 3] = 99;
  assert.equal(validateRpfs(badVariant, registry), false);
  const badAction = blob.slice(); badAction[HEADER + 4] = 0; badAction[HEADER + 5] = 99;
  assert.equal(validateRpfs(badAction, registry), false);
  const badOrder = blob.slice();
  for (let k = 0; k < RECORD; k++) {
    const tmp = badOrder[HEADER + k];
    badOrder[HEADER + k] = badOrder[HEADER + RECORD + k];
    badOrder[HEADER + RECORD + k] = tmp;
  }
  assert.equal(validateRpfs(badOrder, registry), false);
  console.log("RPFS JavaScript structural validator tests passed");
}
