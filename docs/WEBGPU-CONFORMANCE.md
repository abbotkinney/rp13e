# WebGPU profile integration and conformance contract

**Status:** the repository now contains an executable optional browser runtime for fixed-width table lookup and range-mask operations in [WEBGPU-RUNTIME.md](WEBGPU-RUNTIME.md). This does not make WebGPU a required transport or alter existing binary tables or registry digests.

## Implemented increment

- CPU-side SHA-256 verification against a supplied manifest digest before upload.
- Explicit schema adapter and aligned storage-word packing.
- GPU batch row lookup and field range-mask compute.
- CPU oracle functions and Node tests.
- Browser demo for the generated fixed-width anchor fixture.

The current runtime is generic and only accepts fixed-width records with 32-bit aligned fields. The generated anchor table fits this ABI. The variable-length atom dictionary and provisional JSON expansion-rule fixture do not yet have frozen binary schemas and are not uploaded to the GPU.

## Role split

- The canonical registry, table generator, packer, and golden vectors remain CPU-side and deterministic.
- Browser runtimes may upload already-validated fixed-width records to GPU storage buffers for parallel lookup, filtering, and visualization.
- A GPU result is advisory until checked against the canonical CPU implementation and golden vectors.
- Do not move registry mutation, identity, peer authorization, revocation, replay protection, or signature verification into WGSL.
- ESP32/C99 runtimes remain independent of WebGPU.

## Stable GPU upload ABI

Every adapter declares table ID, schema version, content digest, row count, record width, byte order, field offsets and signedness, storage alignment, memory cap, dispatch bounds, output status codes, and overflow behavior. Arbitrary packed table bytes are decoded and validated on the CPU, then uploaded as explicitly packed u32 words.

## Required conformance checks

For each adapter, compare every GPU output field with the CPU oracle. Include empty tables, one-row tables, maximum indices, out-of-range indices, signed minimum/maximum values, overflow, unknown IDs, digest mismatch, and truncated input. Test dispatch sizes around workgroup boundaries (1, 63, 64, 65, and maximum supported batch).

The committed Node tests exercise CPU ABI packing, lookup, and range-mask behavior. They do not execute WGSL. Browser shader compilation, GPU/CPU parity, device loss recovery, and performance benchmarks remain NOT RUN until run on target browsers/devices.

## Hashing and trust boundary

Web Crypto SHA-256 verification remains the integrity authority. A digest manifest must itself be trusted; use a signature or separately trusted digest when the manifest comes from an untrusted distribution. Do not implement a bespoke WGSL SHA-256 path as a prerequisite.

## Relation to RP13

RP13's 13-byte frame protocol is a separate profile. RP13's receiver may use a related rendering pattern, but must not reinterpret RP13 fields as RP-13E table records.
