# LWeb Machine Runtime 0.1 (Experimental)

## What it is

An executable, standard-library Python daemon that gives a machine:
- a stable configured RP13E node identity and machine manifest;
- an authenticated TCP peer handshake (fresh 256-bit challenge + HMAC-SHA256 proof);
- compact 19-byte experimental x256 telemetry-frame exchange;
- receiver-side decoding with the receiver's own metric dictionary;
- durable replay-counter and accepted-event persistence (SQLite locally or shared PostgreSQL via DATABASE_URL);
- a read-only HTTP status surface and a small LWeb landing page.

The namespace is **\`lweb://mesh\`**. The human-facing entry page is served at the daemon's HTTP root. \`lweb://join\` is reserved for a future enrollment flow; no public invite or active enrollment token is generated in this release.

## Start two local nodes

Copy the example JSON files to private config locations and replace the example PSKs with independently generated 32-byte keys. For this first symmetric demo, the same pairwise key is configured on both sides; production should use directional keys and a proper enrollment/key-rotation system.

\`\`\`sh
python machine_runtime.py --config config/machine-b.example.json --db /tmp/node-b.sqlite3 --tcp-host 127.0.0.1 --tcp-port 9133 --http-host 127.0.0.1 --http-port 9132
\`\`\`

In another terminal, send from node A using a small Python call to \`send_frame\` after loading the sender profile and the pairwise key. The daemon exposes:
- \`GET /\` — LWeb Mesh landing page
- \`GET /health\` — process health
- \`GET /manifest\` — local node manifest
- \`GET /status\` or \`/api/status\` — peer, counters, durable event count, last record

The two-node Docker Compose example starts both daemons on an isolated bridge network:
\`\`\`sh
docker compose -f docker-compose.machine-runtime.yml up --build
\`\`\`
Node A status is \`http://localhost:9131/status\`; node B status is \`http://localhost:9132/status\`. TCP ports are 9130 and 9133 on the host.

## Wire and compatibility

No RP-13 13-byte base frame or RP13E x256 envelope layout is changed. No opcode is added or repurposed. The daemon uses the existing experimental telemetry opcode 0x24 and the existing experimental 19-byte x256 envelope. This is not a ratified profile.

## Security boundary

- Pairwise PSKs are provisioned in local JSON configuration. The example key is intentionally fake and must never be reused.
- The handshake authenticates possession of the configured PSK and checks the sender node ID against the shared enrollment registry. A missing or revoked identity is rejected before a challenge is issued. The frame envelope authenticates each compact packet.
- SQLite persists accepted counters and events across daemon restarts in local mode. With DATABASE_URL, the enrollment service and every runtime share PostgreSQL for machine status, revocation, replay counters, and event records.
- TCP payloads and HTTP status are not encrypted by this daemon. Bind to loopback or a trusted private network; use a VPN or TLS termination before any Internet exposure.
- The initial example uses one pairwise key for both directions. Production requires directional keys, secure enrollment, rotation/revocation, rate limiting, bounded message sizes, hardened TLS, and operational monitoring.
- HTTP status is read-only but currently unauthenticated. Do not publish it to an untrusted network.
- No arbitrary MCP tool is invoked, no RPRL permission is granted, and no RPFS state transition is executed by this runtime.

## Status labels

This is an executable development runtime with a real TCP socket path and durable local event storage. A successful localhost/container exchange is a software-network integration test, not proof of two physical devices or an Internet deployment. The public LWeb network does not exist yet. The invitation API defaults closed (LWEB_ENROLLMENT_ENABLED=false) and must stay closed until shared PostgreSQL, TLS to the database, public HTTPS, rate limiting, and secret management are verified.
