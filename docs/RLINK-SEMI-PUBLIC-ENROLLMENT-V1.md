# R-LINK Semi-Public Enrollment v1

**Status:** proposed protocol and deployment gates. Public enrollment remains CLOSED until every production security gate is satisfied.

## 1. Advertisement is not enrollment

A public advertisement is a discovery hint, not a credential and not a grant of trust. It may contain protocol/profile versions, ephemeral or pseudonymous node identifier, public-key fingerprint or public key, declared transport and capability hints, bounded contact/availability information, advertisement expiry and signature.

It MUST NOT contain private keys, session keys, bearer tokens, personal contact data or sensitive neighbor/route tables. Self-declared capabilities are advertised, never verified.

Unidentified advertisements receive no command authority, trusted routing status, access to private telemetry or automatic relay.

## 2. Enrollment lifecycle

1. Discover (L0): receive a size-limited advertisement. Validate syntax and expiry. Apply per-source and global rate limits.
2. Sponsor or admission ticket: require one of owner-issued single-use invitation, operator-approved sponsor voucher, or explicitly configured local admission policy. Tickets are random, short-lived, single-use, audience-bound and scope-limited. Do not use a reusable global enrollment secret.
3. Identify (L1): candidate proves possession of its private key by signing a fresh server nonce and transcript. Bind key fingerprint, protocol profile, candidate ID, endpoint and requested scope. Prevent replay with a unique challenge ID and expiry.
4. Establish protected session: use an approved key-agreement/KDF/AEAD profile with transcript binding, directional keys, unique nonces and explicit key epoch. The experimental RP13E x256 24-bit-tag profile is not sufficient for semi-public enrollment.
5. Quarantine: candidate can access only the admission/interview service. Apply CPU, memory, request, byte, concurrency and time limits.
6. Interview: run only schema-validated allowlisted read-only tests and local software fixtures. State-changing and unknown operations require explicit human approval and a disposable test target.
7. Qualify: produce signed evidence records and calculate the capability score. Verify codec round-trip with an independent receiver.
8. Approve scope: operator/sponsor explicitly approves the exact role/capability, traffic class, quotas, expiry and policy version. No score automatically grants relay or administrative privileges.
9. Issue grant: issue a signed, revocable, expiring capability grant bound to the candidate key. Establish per-peer session keys. Never issue a network-wide shared PSK.
10. Renew/revoke: rotate keys and re-interview on expiry, version change, evidence expiry, compromise, policy change or suspicious behavior. Revocation must propagate to peers and gateways.

## 3. Cryptographic requirements

- Unique long-term identity key per node; private key never leaves the node.
- Fresh challenge-response proving possession; bind negotiated parameters to the signed transcript.
- Standard reviewed key agreement, KDF and AEAD; do not invent primitives or use CRC/hash fingerprints as authentication.
- Separate directional session keys and per-session nonce/counter state.
- Persistent, atomic replay protection across reboot for any node accepting privileged or relay traffic.
- Key epoch, expiry, rotation and revocation.
- Per-peer keys; compromise of one node must not reveal a universal network secret.
- Constant-time tag verification and secure key erasure where platform support exists.
- Cryptographic profile selection is explicit and anti-downgrade protected.

The exact production cryptographic suite and tag/nonce sizes must be ratified in a separate security profile and reviewed before opening semi-public enrollment. This document deliberately does not bless the experimental 19-byte x256 wrapper as production-ready.

## 4. Security gates before semi-public enrollment

| Gate | Required proof | Failure action |
|---|---|---|
| G0 — protocol | exact version/profile, strict parser, bounded lengths, reserved-bit rejection | reject |
| G1 — identity | key possession challenge, transcript binding, expiry | reject/quarantine |
| G2 — crypto | approved suite, directional keys, nonce uniqueness, tamper tests | keep enrollment closed |
| G3 — replay/downgrade | persistent replay test, reboot test, legacy downgrade rejection | keep enrollment closed |
| G4 — isolation | quarantine sandbox, read-only allowlist, resource and rate limits | keep enrollment closed |
| G5 — qualification | independent receiver reconstruction, signed evidence, hard-gate scoring | no role grant |
| G6 — authorization | reviewed RPRL policy, explicit scope, expiry, quotas, revocation | no privileged capability |
| G7 — operations | audit log, monitoring, key rotation/revocation drill, recovery procedure | keep enrollment closed |
| G8 — deployment | HTTPS/WSS for gateway, secure storage, backups, update/rollback, owner approval | keep enrollment closed |

A successful interview is not a substitute for G2/G3. A signed advertisement is not proof that a node is safe. Passing tests is not operator approval.

## 5. Abuse controls

- No arbitrary internet probing; discovery only on owner-authorized networks, configured registries or explicit invitations.
- Strict advertisement size, frequency, lifetime and per-source quotas.
- Single-use, short-lived, audience-bound admission tickets.
- Quarantine before trusted access.
- No unauthenticated forwarding, route advertisement, store-and-forward, blob upload or command execution.
- Separate limits for CPU, memory, bytes, requests, concurrent interviews and test duration.
- Preserve audit evidence without logging secrets.
- Revocation takes precedence over cached capability scores or stale advertisements.

## 6. Current release status

The RP13E x256 reference decoder is experimental: 19-byte packet, 13-byte inner frame, 2-byte counter and 3-byte keyed BLAKE2s tag. It has no production key provisioning, durable replay store, full firmware integration or independent cryptographic review. RP13 v1 has no native authentication. Therefore L0 advertisements may be prototyped with strict limits, but L1-L4 production trust grants are not enabled. Semi-public enrollment, public relay and privileged worker execution remain CLOSED until G0-G8 are evidenced and approved.
