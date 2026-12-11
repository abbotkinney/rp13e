# Oscar ↔ R-LINK Governance Contract v1

**Fail-closed integration proposal.** No live enrollment or privileged radio operation is enabled.

## Authority separation
- HR (Hardware & Resource Relations) interviews allowlisted read-only capabilities, scores evidence and recommends a role. It cannot issue credentials or leases.
- Oscar resolver returns only OK, DEFER or REFUSE. It has no APPROVE result, cannot mint grants and cannot mutate Supervisor state.
- Phonecian Supervisor is the sole issuer of expiring scoped leases, quotas and revocations.
- R-LINK validates identity and enforces signed grants; observations never elevate trust.
- Venice Oracle stores governance evidence and decisions; it is not a competing credential issuer.

## Sequence
1. R-LINK receives a bounded advertisement: observation only.
2. Candidate proves possession of its unique key with a fresh challenge bound to protocol/profile/scope.
3. Quarantine; allow only admission and bounded read-only interview.
4. HR returns evidence. Advertised/invoked/blocked/failed are not verified; verified is review-eligible only.
5. Oscar evaluates signed request and policy: OK continues to Supervisor; DEFER retains quarantine; REFUSE rejects and records reason. OK is not a grant.
6. Phonecian independently checks human approval and resource budget, then issues or denies a signed expiring lease.
7. R-LINK validates lease signature, subject, exact scope, quotas, expiry, policy version and revocation epoch on every privileged path.
8. Revocation invalidates cached grants before further privileged action.

State path: OBSERVED → IDENTIFIED → QUARANTINED → INTERVIEWED → OSCAR_OK → SUPERVISOR_GRANTED → ACTIVE. Any stage may become DEFERRED, REFUSED or SECURITY_HOLD. ACTIVE may become REVOKED. No HR score directly activates a node.

Every decision binds request ID, candidate fingerprint, nonce, policy digest/version, HR evidence digest, requested scope, decision, reason, timestamp and expiry. The Supervisor signed lease is a separate artifact.

Unknown Oscar results, stale/missing signatures, nonce reuse, policy downgrade, expired grants or unavailable revocation state deny privileged operations. Relay/operator roles require separate human approval. No remote radio configuration or transmit operation is exposed by discovery APIs.

## Validation boundary
The Oscar JSON schema constrains the decision record shape and the outcome
vocabulary. The local semantic validator additionally checks timestamp order,
maximum lifetime, expiry, unique bounded scopes and binding to the pending
request. Neither one verifies a signature nor provides durable nonce replay
protection. Production callers must verify the Oscar signature against a pinned
trusted key and atomically consume the nonce in a durable replay store before
treating the decision as authentic. Even an authentic Oscar OK only permits
the workflow to continue to Phonecian; it is never a lease or an activation.

The cross-workstream ownership and data contract is documented in
[RLINK-GOVERNANCE-INTEROP-MATRIX-V1.md](../../docs/RLINK-GOVERNANCE-INTEROP-MATRIX-V1.md).

## Release
Public enrollment and privileged radio operations remain disabled. A passing
test never flips a release gate; reviewed evidence and explicit operator
release are required.
