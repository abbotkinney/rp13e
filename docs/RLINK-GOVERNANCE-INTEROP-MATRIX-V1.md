# R-LINK governance interoperability matrix v1

**Status:** contract and test boundary; not a production trust implementation.
This coordinates independently owned PR #18, #19, #23 and #16 workstreams.
It does not transfer code ownership or change their branches.

## Authority and data ownership

| Layer | Owns | May assert | Must not assert |
|---|---|---|---|
| Gateway / PR #16 | Native transport, MAC/channel access, delivery observations | Authenticated gateway reports and transport facts | Peer identity, enrollment, HR qualification, leases, Oscar outcomes |
| R-LINK foundation / PR #18 | Envelope parsing, admission state, qualification evidence | Structural validity and policy eligibility | Production identity without proof; authority from qualification |
| HR / PR #19 | Bounded read-only capability interview and MQT-1 evidence | Advertised, invoked, blocked, failed, independently evidenced capability states | Credentials, leases, radio permission, final approval |
| Oscar / PR #19 | Governance evaluation | OK, DEFER, REFUSE decision evidence | APPROVE, credentials, leases, quotas, revocation, radio control |
| Phonecian Supervisor | Human approval, resource budgets, leases, quotas, revocation | Signed, scoped, expiring lease state | Proof that a radio peer possesses a key unless identity is independently bound |
| CHIRP federation / PR #23 | Federation records, descriptors, reverse references, contact/path selection, contribution evidence | Parsed federation data and evidence references | Identity trust, rights, action authority, relay authority, credits, enrollment |
| RTile / PR #19 | Regional spatial indexing and observed capacity | Coarse public regional observation counts | Identity, qualification, infrastructure certification, authority |
| LWeb | Read-only visualization | Display of feed status and explicitly labeled states | Mutation, enrollment, lease issuance, privileged radio operations |

## Required interpretation rules

1. Gateway authentication authenticates the gateway report, not each peer in its inventory. Gateway-reported peers remain observed.
2. A CHIRP advertisement or descriptor is untrusted input until its issuer signature and session binding are verified by a separately approved cryptographic implementation. Parsing and canonical encoding are not proof.
3. CHIRP rights and standing notices are data records only. They cannot create R-LINK grants, Phonecian leases, or radio permissions.
4. A CHIRP path/contact selection chooses a feasible transport path; it does not authorize sending. Every send still passes the gateway native authorization and R-LINK admission/lease checks.
5. HR verified evidence means the stated test evidence was independently observed; it is not a trust credential or admission decision.
6. Oscar OK means governance evaluation may proceed to the Supervisor. It is not human approval, a lease, or an instruction to activate a node.
7. Only Phonecian Supervisor issues scoped, expiring leases. R-LINK must bind the lease subject to the cryptographically authenticated peer and enforce scope, expiry, quota, policy version, and revocation on each privileged path.
8. RTile and collector counts are observational. A Supervisor telemetry-ID match is not cryptographic proof of the observed radio peer.
9. Public enrollment and privileged radio operations remain disabled until every corresponding release gate has reviewed evidence and an explicit operator-controlled release.

## Oscar decision validation boundary

The Oscar decision JSON schema constrains serialized shape and outcome vocabulary.
The local decision validator adds timestamp, lifetime, duplicate-scope, and
pending-request binding checks. Neither performs cryptographic signature
verification or durable nonce replay prevention. Production acceptance requires:

- strict schema and semantic validation;
- signature verification against a trusted Oscar key and key epoch, with
  algorithm/profile pinning and anti-downgrade;
- atomic nonce consumption in a durable replay store, scoped to issuer,
  subject, request and key epoch;
- binding to the exact pending request, subject fingerprint, policy digest,
  HR evidence digest and requested scopes;
- expiry and policy-version checks;
- separate Phonecian human-approval/resource-budget decision and signed lease;
- R-LINK lease signature, subject, scope, quota, expiry and revocation checks.

No structural validator can declare an Oscar decision trusted. No component may
translate Oscar OK directly into an active state.

## CHIRP and gateway integration handshake

The first integration adapter must be read-only and consume these facts only:

- R-LINK node state: observed / identified / quarantined / admitted / revoked;
- authenticated peer fingerprint and session-binding result, when available;
- Supervisor lease reference/status, never raw secret material;
- Oscar decision reference/status, with OK remaining non-authorizing;
- CHIRP descriptor/reference identifiers and validation status;
- transport capabilities and contact/path observations.

Until the foundation exports a stable versioned API for those facts, PR #23
remains an isolated federation-core crate and PR #16 remains owner of
gateway-specific transport behavior. Do not copy their code into PR #19.

## Known outbound integration blocker

PR #16 currently implements adapter registration, route selection and native
gateway policy checks. It does not yet consume cryptographically verified
Phonecian leases for each outbound action. The PR #19 collector now hard-denies
both message submission and gateway outbox polling while the release gate is
closed, including stale queued messages. This hard gate is not a substitute
for the missing lease enforcement. PR #16 remains independently owned; its
outbound path must be updated and tested by that workstream before transmit
can be considered eligible for a later security review.

## Release invariants

- Public enrollment remains disabled.
- Privileged radio operations remain disabled.
- No live key provisioning, enrollment, radio transmit, or deployment is
  performed by these integration tests.
- Test fixtures and callback stubs are not production cryptography or replay
  storage.


## HTTP inventory privacy contract

The collector exposes only aggregate counts to unauthenticated snapshot
requests. Detailed snapshot, node/gateway/channel inventory and SSE are
private-room authenticated. The trusted reverse proxy injects the room token
from a server-side secret and replaces any client-supplied Authorization
header. The browser never receives that token. Dashboard deployment remains
blocked until the proxy boundary, HTTPS and aggregate-redaction behavior are
reviewed together.
