# RP-13E Machine Semantic Registry v0.1 (Experimental)

## Purpose

Provide a local, deterministic semantic layer between MCP machine interviews, machine classes, RPRL/RPFS policy/state tables, and RP-13E transport. The registry stores typed subject-predicate-object facts and builds three covering indexes: SPO, POS, and OSP.

This is an experimental registry profile, not a complete RDF implementation, not a SPARQL engine, and not a ratified RP13/RP13E wire extension.

## Model

- Entity: stable machine, service, tool, metric, capability, class, or evidence identifier.
- Triple: subject, predicate, object, with a graph identifier for provenance grouping.
- Dictionary: deterministic term-to-integer mapping derived from sorted terms.
- Indexes: SPO, POS, and OSP sorted permutations over the same canonical triples.
- Machine class: typed category such as monitoring-agent or telemetry-provider.
- Capability evidence: advertised, invoked, verified, blocked, or failed.

The three-index cover supports all eight basic triple patterns. SPO serves subject-bound patterns, POS serves predicate/object-bound patterns, and OSP serves object-bound patterns. The implementation filters residual bound terms to guarantee correct results.

A three-index cover is a space-conscious lookup strategy. Six permutations may be useful for join ordering and more complex query workloads.

## Trust and qualification rules

1. MCP tool discovery establishes advertised, not verified, capability.
2. A recorded read-only tool call establishes invoked.
3. Verified requires explicit evidence references and successful end-to-end receiver reconstruction.
4. Unknown or state-changing MCP tools are not invoked by this qualification layer.
5. Capability facts are descriptive evidence. RPRL remains the authorization gate; RPFS remains the event/state-transition gate.
6. Evidence identifiers in v0.1 are report-local references, not signed attestations. Production requires issuer identity, timestamps, signatures, expiry, revocation, and trust policy.

## Netdata MCP reference interview

The live lab ingests the actual Netdata MCP tool list and metric observations, then builds facts for a local Netdata monitoring agent, its MCP service and tools, its machine classes, observed metrics, and invocation and transport status. The interview invokes only an explicit read-only allowlist: list_nodes, list_metrics, get_metrics_details, and query_metrics. Calls use bounded arguments derived from advertised schemas and an exact discovered node/context where required. Tool-level errors and blocked calls are recorded separately from successful invocation. No alert mutation, function execution, or other state-changing tool is invoked.

The sender emits authenticated frames and a test-only wire bundle; a separate Python receiver process independently authenticates, replay-checks, decodes, and compares reconstructed records against the expected observations. CI tests tamper rejection and duplicate-counter replay rejection. The interview uses this independent receiver report as evidence. The bundle includes an ephemeral test PSK and an out-of-band dictionary for CI only; this is not production key provisioning or a deployed second machine.

The test exercises forward lookup (tools advertised by a service), reverse lookup (providers of a metric), and all eight triple patterns. Only query_metrics is eligible for verified status in this profile, and only when actual observations and an exact independent receiver round trip are both present; other successful read-only calls remain invoked. The registry is a local semantic representation; it is not itself transmitted as a full graph in the 19-byte envelope.

## RPRL/RPFS adapter boundary

The experimental semantic adapter consumes interview evidence and produces dry-run policy/state candidates only. A capability must be verified, have an explicit mapping, and have `approved: true` in that mapping before candidate tables are compiled. The RPRL candidate is checked against the supplied peer capability mask and authentication state. The RPFS candidate must use a trusted-local event ID (0x80..0xFF) and locally installed variants/primitives.

Even when candidate binaries compile, the adapter returns `authority_granted: false` and `state_transition_executed: false`. It does not persist, deploy, install, or apply either table. No default mapping exists for Netdata's query_metrics capability.

## Compatibility boundaries

- No changes to RP13's 13-byte frame or RP13E x256's 19-byte envelope.
- No changes to existing opcode meanings, including 0x22 and 0x23.
- No automatic policy grants from discovered or verified capabilities.
- No changes to Venice Oracle.
- Dictionary distribution, multi-node replication, conflict resolution, signatures, persistence, and graph delta transport remain future work.

## Run tests

    python -m unittest discover -s tests -p 'test_semantic_registry.py' -v
    python -m unittest discover -s tests -p 'test_independent_receiver.py' -v
    python -m unittest discover -s tests -p 'test_semantic_policy_adapter.py' -v
    python scripts/netdata_live_mcp_lab.py --replay /tmp/netdata-mcp-observations.json --output /tmp/rp13e-live-report.json --bundle-output /tmp/rp13e-wire-bundle.json
    python scripts/rp13e_independent_receiver.py --bundle /tmp/rp13e-wire-bundle.json --output /tmp/rp13e-independent-receiver.json
    python scripts/netdata_semantic_qualification.py --input /tmp/netdata-mcp-observations.json --receiver-report /tmp/rp13e-independent-receiver.json --output /tmp/netdata-semantic-interview.json
