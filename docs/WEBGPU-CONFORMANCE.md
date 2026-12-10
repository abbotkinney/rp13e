# WebGPU profile integration and conformance contract

**Status:** implementation guidance for the RP-13E table/runtime profile. This does not make WebGPU a required transport or alter any existing binary table or registry digest.

## Role split

- The canonical registry, table generator, packer, and golden vectors remain CPU-side and deterministic.
- Browser runtimes may upload already-validated fixed-width records to GPU storage buffers for parallel lookup, filtering, and visualization.
- A GPU result is advisory until checked against the canonical CPU implementation and golden vectors.
- Do not move registry mutation, identity, peer authorization, revocation, or signature verification into WGSL.
- ESP32/C99 runtimes remain independent of WebGPU.

## Stable GPU upload ABI

A runtime must declare an explicit adapter for each table schema: table ID, schema version, content digest, row count, record width, byte order, field offsets and signedness, storage alignment, memory cap, dispatch bounds, output status codes, and overflow behavior.

Never cast arbitrary packed table bytes directly to WGSL structs. WGSL storage alignment can differ from packed wire layouts. Decode and validate fields on the CPU, then upload an explicitly packed storage representation. Unknown schema versions are rejected, not guessed.

## Required conformance checks

For each GPU adapter, use the same checked-in vectors as the CPU runtime and compare every output field. Include empty tables, one-row tables, maximum indices, out-of-range indices, signed minimum/maximum values, overflow, unknown IDs, digest mismatch, and truncated input. Test dispatch sizes around workgroup boundaries (1, 63, 64, 65, and maximum supported batch).

The CPU implementation remains the normative oracle. Device loss, unavailable adapters, validation errors, or mismatches must fall back to CPU and must never produce an accepted authorization or identity decision.

## Hashing and trust boundary

Do not implement a bespoke WGSL SHA-256 path as a prerequisite. Browser `crypto.subtle.digest("SHA-256", ...)` or the existing audited host implementation remains the integrity authority. GPU acceleration is appropriate for bulk table visualization and independent, non-authoritative scans after digest verification.

## Performance and portability

WebGPU is optional and browser/driver dependent. Measure upload, dispatch, readback, and rendering separately; for small registries, CPU execution may be faster. Do not claim a speedup without benchmark data. Keep memory caps, cancellation, and a CPU fallback.

## Relation to RP13

RP13's 13-byte frame protocol is a separate profile. An RP13 browser adapter may reuse this validation pattern, but must not reinterpret RP13 fields as RP-13E table records.
