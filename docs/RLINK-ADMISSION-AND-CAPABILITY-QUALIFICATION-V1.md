# R-LINK Admission and Capability Qualification v1

**Status:** proposed policy built on the existing experimental MCP Machine Capability Interview and Machine Semantic Registry. It is not a security certification.

## 1. Core rule

Admission is not a single yes/no test. Separate four independent facts:

1. Identity: which key-controlled candidate is connecting?
2. Capability: what has it demonstrated it can do?
3. Trust: what evidence and sponsor/owner approval does the network accept?
4. Authority: which actions is it explicitly permitted to perform?

A capability score never creates authority by itself. RPRL remains the authorization gate and RPFS remains the state-transition gate. The existing semantic adapter remains dry-run until a human/operator-approved policy mapping is installed.

## 2. Capability evidence states

Preserve the existing registry states exactly:

| State | Meaning | May grant a role? |
|---|---|---|
| advertised | Claimed in metadata/schema only | No |
| invoked | Called, result not independently validated | No |
| verified | Bounded test passed and evidence independently checked | Eligible for review only |
| blocked | Could not safely run or lacked required input/permission | No |
| failed | Test ran and failed | No; may trigger quarantine |

Evidence must bind candidate key fingerprint, software/build version, test ID, sanitized arguments, environment, timestamp, result, limitations and immutable artifact digest/reference. Never store bearer tokens or private keys in an interview report.

## 3. Interview command model

The prior MCP Machine Capability Interview prototype is present on the separate branch experiment/machine-semantic-registry-v0.1; it has not yet been ported into this R-LINK foundation branch. The documented workflow to preserve is:

1. identify and bind candidate endpoint, transport, identity and version;
2. initialize MCP and enumerate tools/resources/prompts/schemas;
3. classify every operation as read-only, state-changing or unknown;
4. invoke only explicitly allowlisted read-only tests using schema-valid bounded arguments;
5. observe actual outputs and preserve raw evidence;
6. encode, transmit/loop back, decode and independently reconstruct;
7. issue per-capability evidence records.

State-changing and unknown operations are inventoried but never invoked unattended. Tests run against a disposable fixture or owner-authorized test node, not an arbitrary production node. A software loopback proves codec behavior only; it does not prove RF delivery or physical hardware behavior.


## 3.1 Existing Netdata interview prototype

The earlier prototype is on branch experiment/machine-semantic-registry-v0.1, not yet ported into this R-LINK branch. Its read-only allowlist included list_nodes, list_metrics, get_metrics_details and query_metrics. The recorded experiment snapshot reported 13 advertised tools, 8 observations, 77 semantic triples and 50 dictionary terms; query_metrics was the one verified capability after exact independent receiver reconstruction, while list_nodes was invoked. The reported capability counts were 9 advertised, 3 invoked, 1 verified, 0 blocked and 0 failed. These are historical experiment results, not a fresh run of this PR, and they granted no authority.

## 4. Score model (0–100)

Score only evidence-backed categories. Unrun tests score zero for qualification purposes; a blocked test is not treated as a pass.

| Category | Weight | Evidence |
|---|---:|---|
| Identity and protocol correctness | 20 | key proof, protocol/version validation, parser rejects malformed input |
| Deterministic codec and table compatibility | 20 | golden vectors, registry/dictionary agreement, exact reconstruction |
| Security and replay handling | 25 | authentication, tamper rejection, replay rejection, downgrade rejection, key lifecycle |
| Transport behavior | 15 | adapter contract, MTU/fragmentation behavior, loss/duplicate handling in software harness |
| Operational behavior | 10 | bounded resource use, health reporting, safe failure, update/recovery metadata |
| Policy and abuse resistance | 10 | least privilege, rate limits, quotas, explicit role scope and revocation |

**Hard gates override scores.** Any identity failure, authentication bypass, replay acceptance, downgrade bypass, unauthorized state change, secret disclosure or unsafe test execution prevents promotion regardless of score.

## 5. Admission levels

These are permission tiers, not a universal quality ranking. A node may be highly capable but remain untrusted.

| Level | Label | Minimum evidence | Permitted default behavior |
|---|---|---|---|
| L0 | Advertised | public/self-asserted metadata only | receive/display bounded public advertisements; no trusted commands or forwarding |
| L1 | Identified | proof of possession of candidate private key; fresh challenge; valid protocol profile | quarantine session, interview traffic only, strict rate/byte limits |
| L2 | Verified endpoint | score >= 70; identity, codec and security/replay hard gates; at least one independently verified read-only capability | scoped direct peer service; no relay or privileged mutation |
| L3 | Qualified worker | score >= 80; all L2 gates; task-specific capability tests and operator/sponsor approval | only explicitly assigned worker tasks, bounded inputs/outputs and quotas |
| L4 | Relay eligible | score >= 90; all L3 gates; transport, routing, replay, store/forward, abuse and availability tests; explicit relay approval | relay only approved traffic classes, destinations, quotas and time window |
| L5 | Operator authority | separate human/admin identity, MFA or equivalent strong control, explicit policy approval and audit trail | manage policy/enrollment/revocation; never inferred from node score |

A relay role is never automatically awarded by a numeric score. L4 requires a distinct relay-specific review and an allowlisted scope. L5 is a human/operator authority, not an ordinary device role.

## 6. Role capabilities are independent

Use a capability set, not one mutually exclusive node type. Examples:
- telemetry.read
- telemetry.publish
- task.execute:<task-class>
- store_forward:<traffic-class>
- route.advertise
- route.forward:<scope>
- gateway.translate:<protocol>
- display.status

A node can be L2 and have telemetry.read without having route.forward. A node can be a worker for one task class and not another. Each grant includes issuer, subject key fingerprint, capability, scope, limits, not-before, expiry, policy version, evidence references and revocation handle.

## 7. Qualification outcomes

- Pass: verified evidence, score threshold met, no hard-gate failures; eligible for the next approval stage.
- Partial: some capabilities verified; grant only the individually approved narrow capability.
- Blocked: missing dependency, permission, test input or safe fixture; remain quarantined.
- Fail: hard gate or test failure; deny requested role and optionally quarantine/revoke.
- Expired: evidence or grant lifetime elapsed; re-interview before renewal.

The system must preserve negative results and explain why a capability was not granted. It must not convert blocked to verified because a test was skipped or hardware was unavailable.

## 8. RPRL/RPFS boundary

The semantic registry is descriptive evidence. The policy adapter may produce dry-run RPRL/RPFS candidates only. Production activation requires explicit reviewed mapping, approved=true, peer identity/authentication checks, least-privilege capability intersection, bounded token bucket/quotas, expiry/revocation checks, and separate operator approval for relay, state mutation or administration.

A verified MCP tool does not become remotely callable merely because it passed the interview.
