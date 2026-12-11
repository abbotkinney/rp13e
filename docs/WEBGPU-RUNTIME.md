# RP-13E WebGPU fixed-table runtime

**Status:** executable browser runtime for the fixed-width table ABI below. It is an acceleration layer, not a complete RP-13E protocol engine. The existing RP-13E repository still has draft/demo formats and its cross-runtime conformance matrix remains NOT RUN.

## What is implemented

- SHA-256 verification on the CPU with Web Crypto before any table is uploaded.
- Schema-versioned table adapter with explicit row width, byte order, typed field offsets, row cap, and memory cap.
- CPU packing from source bytes into aligned `u32` storage words. Arbitrary packed bytes are never cast directly to WGSL structs.
- GPU batch row lookup with explicit per-query status.
- GPU field range-mask scan.
- CPU oracle implementations for byte packing, lookup, and range filtering.
- A browser demo using the generated anchor fixture and a manifest emitted by `tools/show_tables.py`.

## Current demo adapter

`anchors.bin` is a fixed-width table of 8-byte records: big-endian signed `lat_e7` at offset 0 and signed `lon_e7` at offset 4. The generator now writes `generated/manifest.json` with row count, schema version, field definitions, and SHA-256 digests for anchors, atoms, and the provisional JSON expansion-rule fixture.

The atom dictionary is variable-length UTF-8 with a JSON offset index; it is not uploaded to this fixed-row GPU adapter. `tables.bin` is currently deterministic JSON demo data, not a frozen RPEX binary table. Neither is represented as a completed GPU table schema.

## ABI and limits

- `tableId`: stable application identifier; not a wire-protocol ID.
- `schemaVersion`: explicit positive integer; unknown versions must be rejected.
- `rowWidth`: 4-byte multiple, 4–4096 bytes.
- `byteOrder`: `big` or `little`, applied while decoding each 32-bit word.
- `fields`: named `i32` or `u32` descriptors with 4-byte-aligned offsets.
- Default maximum table size: 64 MiB; default maximum rows: 1,000,000.
- Lookup dispatch maximum: 4,096 indices per batch.
- Workgroup size: 64; tests should cover 1, 63, 64, 65 and maximum batch boundaries.

## API

```js
import { RP13EWebGPU } from "./rp13e-runtime.js";

const runtime = await new RP13EWebGPU().init();
await runtime.uploadTable(adapter, anchorBytes, manifest.tables.anchors.sha256);
const found = await runtime.lookupBatch("anchors", new Uint32Array([0, 1, 2]));
const mask = await runtime.filterRangeMask("anchors", "lat_e7", 339000000, 340200000);
runtime.destroy();
```

`lookupBatch(..., {readback:false})` and `filterRangeMask(..., {readback:false})` return GPU buffers with a caller-owned `destroy()` function. Readback is opt-in at the API level and defaults to true for inspection/demo use.

## Trust and protocol boundaries

- The manifest digest protects against accidental or malicious byte changes only if the manifest itself is trusted. A signed manifest or separately trusted digest is required when the manifest distribution is untrusted.
- SHA-256 verification and all schema validation occur on the CPU before GPU upload.
- GPU lookup/filter output is advisory and must be checked against the CPU oracle when used for correctness-sensitive work.
- The GPU does not perform RP-13E authentication, replay protection, anti-downgrade, peer capabilities, revocation, identity, leases, Anycast admission, or atomic page-state mutation.
- No registry mutation, authorization, or signature verification is moved into WGSL.
- ESP32/C99 runtimes are independent of WebGPU.

## Run

```sh
python3 tools/show_tables.py
python3 -m http.server 8000
```

Open `http://localhost:8000/webgpu/demo.html`. Web Crypto and WebGPU require a secure context; localhost is treated as secure by modern browsers. Browser GPU execution still needs to be run on target devices before claiming device conformance or performance.
