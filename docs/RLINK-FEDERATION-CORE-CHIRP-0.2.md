# R-LINK Federation Runtime — CHIRP 0.2 implementation record

**Status:** first executable domain-model milestone; draft branch, not merged.

## Ownership boundary

This work is intentionally isolated in `rlink/federation-core/`. It does not
modify the LWeb13 panel, Oscar governance contract, HR prototype, RTile
capacity model, gateway adapters, collector, or their integration PRs. Those
remain owned by the parallel workstream. This crate consumes concepts and
contracts from the R-LINK envelope/admission foundation and does not replace
that foundation.

## Implemented

1. **CHIRP record and wire model:** schema version 2, message kind, context ID,
   sender node, optional target, nonce, dictionary epoch, issue/expiry bounds
   and descriptor references. A canonical fixed-order binary codec now uses
   big-endian integers, explicit target flags, bounded reference counts and
   strict exact-length decoding. It rejects unsupported versions, reserved
   flags, duplicate references, zero nonces, invalid lifetimes and malformed
   records. This codec is serialization, not authentication.
2. **Identity descriptors:** node, device, interface, service, point, content
   and issuer identities are separate kinds. Content requires a cryptographic
   digest; retrieval locator is explicitly not identity.
3. **Typed reverse references:** parent/previous/next/reply-to/callback/
   return-via/predecessor/successor/content/manifest/cache/supersedes/revokes/
   evidence-for/route-via/peer-of/introduced-by. Resolution is context- and
   dictionary-epoch-bound; expiry, unknown IDs and tombstones fail closed.
4. **Adapter profiles:** separate versioned profile type; existing v1
   `max_payload_bytes` is not redefined.
5. **Path/contact primitives:** a path's unfragmented application ceiling is
   the minimum already-derived application payload across all segments.
   Contact windows gate availability; path selection chooses the lowest-cost
   currently available candidate that fits the payload.
6. **FAP1 application payload carrier:** a separate opaque-data frame with
   session ID, transfer ID, total length, deterministic 16 KiB fragment
   boundaries, fragment index/count, and exact payload bytes. Messages are
   bounded to 1 MiB (64 fragments); decoders reject reserved flags, malformed
   lengths, invalid identifiers, and invalid fragment geometry. The in-memory
   reassembler rejects cross-session/transfer fragments and duplicates, and
   preserves bytes while allowing out-of-order arrival. FAP1 does not
   authenticate sessions, verify signatures, encrypt, parse, authorize, or
   grant rights to the carried payload. The caller owns authenticated-session
   validation, timeout/replay policy, concurrency quotas, and custody.
7. **Authenticated-session transfer policy:** a receiver-side state machine
   scoped to a session ID supplied by an already-authenticated outer layer.
   It enforces configurable active-transfer count and byte quotas, a monotonic
   transfer TTL, and bounded completed-ID retention for a replay window. It
   rejects session mismatch, duplicate/replayed completed transfer IDs, and
   new transfers when quotas/cache capacity are exhausted. Progress ACKs report
   fragments received; completion ACKs mean only that bytes were reassembled in
   memory at this receiver. They are not durable-custody or application-delivery
   receipts. The caller must enforce session expiry, authentication, global
   session quotas, durable storage, and end-to-end acknowledgement semantics.
8. **Transport adapter conformance boundary:** sender and receiver helpers
   validate each encoded FAP1 frame against the adapter's declared maximum
   frame and application-payload sizes. Multi-fragment transfers require the
   adapter to declare fragmentation; receiving multi-fragment transfers also
   requires reassembly support and sufficient declared reassembly capacity.
   Matrix tests pass the same canonical bytes through heterogeneous synthetic
   adapter profiles and reject undersized/unsupported profiles. This validates
   the profile contract only; it does not claim conformance of any physical
   transport, modem, radio, driver, or network path.
9. **LTS1 lower-layer segmentation:** complete encoded FAP1 frames may be split
   into LTS1 transport segments when a link MTU is smaller than the FAP1 frame.
   LTS1 has a 36-byte header, fixed per-transfer segment geometry, bounded
   1 MiB reassembly, a 4096-segment ceiling, out-of-order support, duplicate
   rejection, mixed-transfer rejection, and a terminal completed state. A profile-driven helper chooses the stricter of the declared adapter frame and
   application-payload ceilings. The original FAP1 bytes are reconstructed
   exactly before FAP1 decoding. LTS1 is not cryptographic authentication,
   application fragmentation, durable custody, replay persistence, timeout
   policy, or link delivery acknowledgement; the caller owns a bounded,
   expiring per-transfer lifecycle.
10. **Proof-of-Prudence evidence model:** typed evidence levels from self-claim
   through independently verifiable result. Validation records evidence only;
   it does not mint rewards or global reputation.

## Wire format reference

The fixed CHIRP v2 record layout and canonical golden vector are documented in
[CHIRP-V2-CANONICAL-WIRE.md](CHIRP-V2-CANONICAL-WIRE.md).

## Tests added

- CHIRP schema, nonce, and lifetime rejection.
- Canonical CHIRP wire round-trip, deterministic re-encoding, fixed field
  ordering and golden bytes; unsupported version, reserved flags,
  truncation/trailing bytes, duplicate reference and zero-nonce rejection.
- Content descriptor digest required even when a locator exists.
- Reverse-reference duplicate-ID, context mismatch, dictionary epoch mismatch,
  and tombstone/revocation rejection.
- Path ceiling across dissimilar adapter payload limits.
- Contact-window rejection and alternate-path selection.
- Evidence validation.

GitHub Actions run [#9](https://github.com/abbotkinney/rp13e/actions/runs/48682382288)
passed all 7 domain-model tests and Clippy, including the duplicate-reference-ID
regression. The canonical wire codec, fixed golden byte vector and strict decoder tests
were added afterward. Federation core run [#19](https://github.com/abbotkinney/rp13e/actions/runs/48682642139)
passed all 10 tests and Clippy. The stacked R-LINK foundation workflow
[#512](https://github.com/abbotkinney/rp13e/actions/runs/48682303565) also
passed Rust tests, Clippy, table validation, Python gateway tests, C99 header
checks, and collector container smoke checks on the earlier PR head.

The first isolated-crate CI attempt exposed that Cargo treated this crate as
part of the repository root workspace; an explicit local `[workspace]`
boundary fixed that. The next run found one Clippy test-only clone warning;
that was corrected and the final run passed.

## Explicitly not implemented

- Canonical rights/entitlement and credential wire formats; these remain
  undefined pending stable issuer and policy contracts.
- Signature verification, encryption, session binding, key rotation, or
  cryptographic issuer trust.
- Durable or distributed identity/reference registry.
- Reverse indexes, pagination cursors, cache validators and callback delivery.
- Durable bundle custody, store-carry-forward queues, persistent replay state,
  global cross-session quotas, end-to-end delivery acknowledgements, or actual
  route forwarding. FAP1 and the transfer-session state machine provide only
  bounded in-memory framing, reassembly, expiry and per-session quotas.
- Dynamic measured routing costs, route hysteresis or scheduler.
- Ledger persistence, dispute resolution, Sybil/collusion controls, reward
  issuance, service credits, FSC/FCV credentials, or blockchain integration.
- Any live enrollment, privileged radio operations, or hardware tests.

## Coordination rules

- LWeb13 remains read-only.
- Discovery observations are not enrollment or authentication.
- Oscar approval/refusal remains the authority/governance gate.
- RTile capacity is observational and does not certify infrastructure.
- Runtime action authorization remains separate from CHIRP's post-action
  participation-standing stage.
- No public enrollment or privileged radio operation is enabled.

## Next gates

1. Complete: independent Python standard-library golden-vector parity checks
   CHIRP, DSC2, RREF, APF1, EVD1 and FAP1. Next, add decoder and malformed-input
   parity in a second language.
2. Bind signed descriptors and references to authenticated session transcripts.
3. Add durable registry/revocation persistence and privacy/retention policy.
4. Define canonical rights/entitlement and credential formats only after the policy and issuer contracts are stable.
5. Add queue/custody/contact-plan routing and conformance tests.
6. Define evidence issuer, dispute, Sybil and collusion policy before any ledger
   can issue service credits.
