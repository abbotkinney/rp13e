# MCP Machine Capability Interview v0.1

**Status:** experimental operating protocol for machine-to-machine resource onboarding.

This protocol treats an MCP endpoint as a machine/service candidate that must be interviewed, tested, and assigned evidence-backed capabilities. An advertised tool is not proof that the tool works. A successful safe test is evidence only for the exact operation, arguments, server version, permissions, and environment tested.

## Interview stages

### 1. Identify and bind the candidate

Record endpoint and transport; server identity and version from MCP initialize; negotiated protocol version; authentication mode and granted scope (never store bearer secrets in the report); timestamp, test-run identity, and network scope.

Do not probe arbitrary internet hosts. Candidate discovery must come from an explicitly authorized network, configured registry, local discovery mechanism, or owner-approved endpoint source.

### 2. Discover the interface

Call MCP initialize, then enumerate tools and their input schemas, resources and resource templates, prompts, server instructions, and capability declarations.

Preserve the original names, descriptions, schemas, and server instructions as evidence. Do not treat descriptions or schema declarations as verified capability.

### 3. Classify before calling

Classify each tool into:
- **read-only candidate** — discovery, listing, query, search, or retrieval by its documented semantics;
- **state-changing candidate** — create, update, delete, execute, restart, stop, configure, send, or any tool whose effect is uncertain;
- **unknown** — insufficient description or ambiguous schema.

Only explicitly allowlisted read-only candidates may be called during an unattended interview. State-changing and unknown tools are inventoried but not invoked. A tool name alone is not a sufficient safety classification; inspect its description and schema.

### 4. Build a valid test from the schema

For each selected read-only candidate:
- satisfy required parameters only with values obtained from discovery, documented safe test values, or the local test fixture;
- respect declared types, enums, ranges, and array/object shapes;
- do not guess required identifiers or silently omit required fields;
- if a required value cannot be obtained safely, record blocked_missing_input with the schema evidence.

Prefer a small, bounded query against the disposable test node. Never use a production node merely because it is visible.

### 5. Execute and observe

Record exact tool name and sanitized arguments; success/error status and response shape; response size, elapsed time, and any pagination/continuation requirement; source node, metric/context, dimensions, units, timestamps, quality/anomaly metadata, and provenance; any normalization warnings or dropped fields.

Retain the raw response separately from normalized records. Never replace an unrecognized response with invented or guessed readings.

### 6. Test transport and reconstruction

For a transport adapter:
- map the normalized source record to a registered application semantic;
- record dictionary/schema version and synchronization requirements;
- encode, authenticate, transmit, decode, and reconstruct;
- compare the source and receiver representations field by field;
- explicitly test missing values, precision limits, unknown dictionary IDs, tampering, replay, fragmentation, and loss recovery as applicable.

A software loopback proves codec behavior only. It does not prove network, radio, or physical-device delivery.

### 7. Issue an evidence-backed capability record

Every capability must be assigned one of these states:
- **advertised** — present in server metadata/schema only;
- **invoked** — the tool was called, but its result was not independently validated;
- **verified** — a bounded test passed and the result was checked;
- **blocked** — missing permission, input, dependency, or unsupported transport;
- **failed** — the test ran and failed.

The report must bind each claim to candidate identity and version; exact tool/resource; test case and sanitized arguments; evidence artifact/hash or immutable run reference; result, limitations, and timestamp.

Do not promote advertised to verified from a schema, description, or model inference.

## Netdata reference interview

The RP-13E lab implements an initial Netdata adapter:
1. initialize the local Netdata MCP server;
2. enumerate the advertised tool inventory;
3. use list_nodes for node discovery;
4. use the read-only query_metrics tool with schema-valid arguments;
5. normalize Netdata's actual time-series response, including dimension labels, timestamps, units, anomaly rate, and missing/partial annotations;
6. transport the records through the experimental RP-13E x256 profile;
7. verify receiver reconstruction.

The adapter does not call execute_function, alter Netdata configuration, or invoke any state-changing tool. Other MCP servers require their own schema-aware adapters; do not assume Netdata's tool names or response structure are universal.

## Current limitations

- This protocol is experimental and not a security certification.
- Tool safety classification still requires policy review; names and descriptions are not authoritative.
- The current RP-13E telemetry semantic is branch-local and not ratified.
- Metric dictionary distribution, cross-runtime conformance, persistent replay protection, fragmentation/reassembly, and physical transport testing remain separate gates.