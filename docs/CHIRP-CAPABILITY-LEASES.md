# CHIRP v0.1 — Chirp Handshake, Identity, Rights & Permissions

Status: experimental C99 capability-lease engine added; wire-level peer negotiation and end-to-end transport enforcement remain follow-up work. This document records the design discussion and exactly what this milestone changes.

## Name and terminology

**CHIRP** means **Chirp Handshake, Identity, Rights & Permissions**. The established category is capability-based authorization with short-lived capability leases. CHIRP is the RP13E/R-LINK project name for our profile.

A **chirp** is a compact authenticated protocol exchange. A **chirpback** is a reverse-pointer reference to a previously advertised, authenticated descriptor (for example, a capability definition, test definition, peer record, or route/evidence object). Chirpbacks are compression/reference mechanisms, not secrets, keys, permissions, or proof by themselves.

## Design decision

CHIRP is above the authenticated peer session and below application actions:

1. HELLO/advertisement discovers a peer and its public protocol capabilities. It grants nothing.
2. Mutual identity authentication verifies pinned Ed25519 identities.
3. Ephemeral X25519 and transcript-bound derivation establish directional symmetric session keys.
4. A capability test request identifies a capability and test. The verifier issues a fresh CSPRNG challenge.
5. The peer returns proof bound to the challenge, capability, and test.
6. A local verifier validates the proof; a separate policy callback decides whether to grant and for how long.
7. A bounded lease permits the named capability until expiry or explicit revocation.
8. Session replacement invalidates the CHIRP manager because it is bound to the authenticated peer-session transcript.

A successful test is evidence for an authorization decision. It does not reveal or distribute symmetric keys. Session keys remain established by the existing authenticated handshake.

## Capability lease model

The C99 API in `srr1/srr1_chirp.h` and `srr1/srr1_chirp.c` provides:

- Session binding to peer ID and a copy of the handshake transcript.
- CSPRNG-generated 128-bit action-test challenges.
- Test deadlines using caller-supplied monotonic milliseconds.
- A proof-verification callback that receives peer, capability, test, challenge, and proof.
- A distinct policy callback that returns the lease duration.
- A fixed maximum of 16 active leases per manager.
- Capability check, expiry sweep, explicit revoke, and zeroizing clear.

The verifier must validate the semantics of the actual requested action. It must never accept a peer-supplied boolean such as `passed=true`. The policy callback must independently decide which peer may receive which capability and for how long.

## Wire and transport rules

All CHIRP requests, challenges, proofs, lease grants, and revocations exchanged between peers MUST be carried inside `srr1_peer_seal/open` or an equivalent authenticated encrypted session. Do not send them as unauthenticated LoRa advertisements.

The present milestone supplies the local lease engine and callback boundary. It does **not yet** define a final canonical wire encoding, remote grant receipt/verification state machine, distributed revocation service, or automatic enforcement hook in every R-LINK adapter. Those must be implemented and tested before claiming full CHIRP interoperability.

## Reverse pointers and chirpbacks

Reverse pointers can shrink repeated capability and test descriptions by referring to an already authenticated dictionary/descriptor. The reference must resolve within a versioned, integrity-checked context. The authenticated message must bind the pointer value, dictionary/version identifier, and resolved semantic value. Unknown, stale, ambiguous, or mismatched references are rejected; receivers must not silently reinterpret them.

Chirpbacks do not improve the entropy or cryptographic strength of symmetric keys. They reduce repeated bytes and airtime. Directional keys remain separate (initiator-to-responder and responder-to-initiator) and derive from the authenticated session transcript.

## Protocol impact

CHIRP belongs in the transport-independent R-LINK authorization layer. SX1262 is one carrier, not the owner of the policy. Meshtastic, MeshCore, Reticulum/RNode, KISS/AX.25, UDP, Wi-Fi, Ethernet, and future transports can adopt the same capability vocabulary at their R-LINK boundary.

No external protocol wire format is modified by this milestone. Each adapter must preserve its native MAC, channel-access, retry, framing, and regulatory responsibilities. KISS/AX.25 isolation and existing authorization boundaries remain in force. No automatic public enrollment is introduced.

## Verification and limitations

A focused C99 test covers successful/failed proof, policy-issued lease, expiry, challenge timeout, and session-bound manager initialization. The GitHub Actions workflow now compiles and runs that test with strict C99 warnings. ESP-IDF includes the new source in its component build.

CI results must be checked on the resulting PR head before calling the software check passed. No hardware, RF, multi-node radio, external gateway, distributed grant exchange, or production key lifecycle test is claimed by this change.

## Decision / action record — 2026-12-10

**Discussion:** Unlocking keys or permissions from HELLO alone was rejected. HELLO is discovery only. Identity authentication and session-key derivation precede action tests. Tests prove a specific operation; policy decides a narrow permission. Permission should expire or be revoked.

**Decision:** Use CHIRP as the protocol name; use chirpback for a reverse-pointer reference to a known authenticated descriptor. Keep symmetric session keys independent from capability leases.

**Action taken:** Added the C99 session-bound lease engine, challenge and proof callbacks, policy-controlled lease duration, bounded lease table, expiry/revoke/check operations, focused test, ESP-IDF source wiring, and GitHub Actions test step.

**Not yet done:** Canonical wire message format, remote grant verification/exchange, end-to-end action-test orchestration, mandatory authorization checks in all R-LINK adapters, and chirpback wire encoding/conformance vectors.

**Safety boundary:** This remains experimental. Do not treat an authenticated peer as automatically authorized, and do not open public enrollment or production routing based solely on this milestone.
