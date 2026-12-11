# R-LINK Federation Core — CHIRP 0.2

This is an isolated, no-dependency Rust crate for the first executable CHIRP /
federation-runtime milestone. It is deliberately separate from the LWeb13,
Oscar, HR, RTile, gateway, and collector integration folders.

## Included

- Versioned, bounded CHIRP records with context, sender, nonce, dictionary
  epoch, expiry, and descriptor references.
- Canonical CHIRP v2 fixed-order binary codec (big-endian integers, strict
  length/flag/version checks, duplicate-reference rejection).
- Canonical DSC2 identity-descriptor and RREF typed reverse-reference codecs,
  each versioned, bounded, strict about flags/lengths, and pinned by golden
  byte vectors.
- Canonical EVD1 contribution-evidence and APF1 adapter-profile codecs with
  strict fixed-size decoding and explicit non-authorizing semantics.
- FAP1 opaque application-payload framing with caller-supplied session binding,
  fixed-size fragments, bounded reassembly and golden byte-vector parity.
- Per-authenticated-session transfer state machine with fixed TTLs, active
  transfer/byte quotas, bounded replay-ID retention, duplicate rejection and
  receiver-local progress/completion acknowledgements.
- Transport-adapter conformance checks and a small `Fap1FrameAdapter` trait
  that route concrete adapter frames through the same validated FAP1 boundary;
  synthetic loopback tests exercise send/receive and reject-before-send behavior.
- LTS1 lower-layer segmentation carries unchanged, complete FAP1 frames over
  constrained MTUs, with bounded single-transfer reassembly and out-of-order
  support. LTS1 segments are not application-level FAP1 fragments.
- Separate identity descriptor kinds for node, device, interface, service,
  point, content, and issuer. Content identity requires a digest; a locator is
  only a retrieval hint.
- Typed reverse references and chirpback resolution scoped to context and
  dictionary epoch, with expiry and tombstones.
- Versioned adapter capability profiles that preserve the existing
  `max_payload_bytes` ABI meaning by using a separate profile type.
- Conservative end-to-end path payload ceiling and time-window contact checks.
- Evidence records with explicit evidence levels, without reward issuance.

Adapter implementers: see [the R-LINK FAP1 transport-adapter conformance contract](../../docs/RLINK-FAP1-TRANSPORT-ADAPTER-CONFORMANCE-V1.md) for layer ownership, profile truthfulness, ACK semantics, and the required test matrix.

## Run

```sh
cargo test --manifest-path rlink/federation-core/Cargo.toml
cargo clippy --manifest-path rlink/federation-core/Cargo.toml --all-targets -- -D warnings
python3 -m unittest discover -s rlink/federation-core/tests -p 'test_*.py'
```

## Security and scope limits

The CHIRP record, identity descriptors, typed reverse references, contribution
evidence, and adapter profiles now have canonical binary codecs. The broader
rights/entitlement and credential formats remain undefined. FAP1 reassembly is in-memory and bounded to 1 MiB per transfer; fragment
payloads are at most 16 KiB. The transfer-session layer adds bounded in-memory
expiry, per-session active transfer/byte quotas, and replay-ID retention. It
does not provide cryptographic session authentication, durable custody,
end-to-end delivery guarantees, persistent replay state, global cross-session
quotas, or network I/O. Adapter conformance is a deterministic profile-level
contract test; it is not hardware, RF, driver, or over-the-air validation. The crate
performs no signature verification, encryption, key management, distributed
revocation, or durable storage. Callers must bind
records to an authenticated session and verify issuer signatures externally.
No CHIRP advertisement grants rights, runtime action authorization, relay
authority, or participation standing. The existing R-LINK gateway remains the
owner of transport MAC/channel access.

The contribution type records evidence only. No credits, tokens, reputation
scores, FSC credentials, or reward claims can be issued by this crate.
