# Netdata MCP to RP-13E telemetry transport experiment

Status: experimental branch-only application profile; not ratified.

This experiment is based on the research/x64-x256-density branch. It adds one isolated inner application semantic, opcode 0x24, and leaves existing 0x22 WEB_ACTION, 0x23 WEB_PATCH_EX, the RP-13 v1 repository, and their wire meanings unchanged.

## 13-byte inner record (0x24)

| Offset | Bytes | Field | Encoding |
|---:|---:|---|---|
| 0 | 1 | opcode | 0x24 experimental telemetry record |
| 1–2 | 2 | sender ID | u16 big-endian, unicast |
| 3–4 | 2 | metric ID | u16 big-endian, receiver-side dictionary ID |
| 5–6 | 2 | timestamp offset | u16 seconds from shared session epoch |
| 7–10 | 4 | value | signed int32 big-endian, scaled by dictionary 10^scale |
| 11 | 1 | quality | valid=1, stale=2, anomaly=4, estimated=8, missing=16 |
| 12 | 1 | sequence | u8 application record sequence |

Both ends require the same metric dictionary (ID, metric name, unit, decimal scale) and session epoch. Unknown IDs, unsupported precision, out-of-range values, invalid quality bits, and invalid sender IDs fail closed. A missing record has a zero value field and the missing flag. A numeric value that cannot be represented exactly at the declared scale is rejected rather than rounded.

## x256 envelope

The inner frame is carried in the existing experimental 19-byte x256 envelope (header + counter + 13-byte inner + 3-byte keyed BLAKE2s tag). The x256 sender extractor is extended to recognize opcode 0x24 with sender ID at bytes 1–2. Existing 0x22 and 0x23 extraction paths remain unchanged. Existing x256 limitations remain: 24-bit tag, in-memory replay counter, and no production key lifecycle.

## MCP source

netdata_mcp.py is a small standard-library MCP Streamable HTTP client. It initializes the session, lists actual tool names/schemas, and can call a selected tool. Example commands:

    NETDATA_MCP_URL=http://127.0.0.1:19999/mcp python netdata_mcp.py
    NETDATA_MCP_URL=http://127.0.0.1:19999/mcp python netdata_mcp.py --call-tool query_metrics --arguments '{"node":"..."}' --output netdata-result.json

Use NETDATA_MCP_TOKEN only if the local endpoint requires bearer authentication. Only query an authorized test node. Discover tools and schemas from the deployed server; do not assume every Netdata version exposes the same names or arguments. This client has not yet been validated against a live Netdata MCP endpoint.

The raw MCP response must be inspected and normalized into records with node, sender_id, metric, unit, value, timestamp, and quality fields. The normalizer must preserve provenance and source timestamp. The included benchmark consumes a normalized fixture; it deliberately does not guess at an unknown live tool response schema.

## Reproduce

    python -m unittest -v tests/test_netdata_telemetry.py
    python bench_netdata_mcp.py --iterations 1000
    python netdata_mcp.py --endpoint http://AUTHORIZED-NETDATA-TEST-HOST:19999/mcp

The fixture benchmark is software loopback, not RF/UDP/physical-device testing. It excludes dictionary distribution. It measures encoding and authenticated decode, and verifies reconstruction of the tested fields. Next gates: live MCP extraction and schema-specific normalization; dictionary synchronization and its byte cost; fragmentation/reassembly and loss recovery; two-device delivery; latency, throughput, CPU, memory, and radio airtime; independent cross-runtime conformance. No production or privileged action path is implied.