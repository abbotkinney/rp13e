# R-LINK integration milestone: LWeb13, HR, Oscar and RTile

This milestone wires existing prototypes into a coherent fail-closed workflow.
It does not change RP13 v1's 13-byte frame and does not open enrollment.

## LWeb13
The LWeb13 browser consumes R-LINK's `GET /api/v1/snapshot` and
`GET /api/v1/events` (SSE) via a same-origin reverse proxy at `/rlink`.
Unauthenticated snapshot requests return aggregate-only counts; detailed
snapshot data, gateway/node/channel inventory and SSE require the private room
token. The reverse proxy must inject the bearer token from a server-side secret;
never place the token in browser JavaScript, HTML, local storage or an
EventSource query string. If the proxy does not inject the token, the panel
receives only the public aggregate summary and private SSE is rejected.
The panel is read-only. The old RP13 WebSocket remains the separate 13-byte
binary transport. Cross-origin deployments require an explicit CORS policy.

## Observation and trust states
A gateway's authenticated event report authenticates the gateway only.
Every peer reported through that gateway is stored as `observed`,
`enrolled=false`, `qualified=false`, `authorized=false`. Only a separately
approved enrollment/credential workflow can change these states. RTile is
optional metadata and is never identity proof.

## HR → Oscar → Phonecian → R-LINK
HR's port imports the earlier semantic registry and RPRL/RPFS dry-run
implementation and provides a bounded interviewer. It invokes only the four
read-only allowlisted tools, with at most three attempts. Oscar's signed
decision evidence has OK/DEFER/REFUSE only. Phonecian Supervisor alone issues
leases. R-LINK enforces the separately signed lease. No score or Oscar OK
grants authority.

## RTile / regional capacity
RTile parent coordinates encode 49×49 nominal 1-km cells for the 30×30-mile
regional discovery envelope. A child index represents one of 100 nominal
100-m subcells. The collector accepts gateway-reported tile metadata and
returns an observation-only capacity summary. The 300–500 participant
hypothesis remains tied to a measured local-core tile set; area and density
remain null until the boundary is measured.

## Security release
`governance/security-gates-v1.json` is fail-closed. Public enrollment and
privileged radio operations remain false. A passing software test cannot
change a release gate. Production identity, approved AEAD/key agreement,
nonce/replay safety, revocation, secure deployment, backup/recovery and
independent security review remain required.

## Phonecian Supervisor read-only view

The collector can optionally call Phonecian Supervisor
`GET /v1/supervisor/rlink-authorizations` using the dedicated
`PHONECIAN_SUPERVISOR_RLINK_READ_TOKEN` (not the admin token). The response
joins operator-attested telemetry-node bindings to active, unexpired leases.
R-LINK displays a boolean `supervisor_lease_active` and feed health. It removes
worker IDs, lease IDs, scopes and expiry from public node records.

This proves only that the Supervisor has an active lease associated with the
operator-bound telemetry ID. It does not prove the observed radio peer owns
that identity key. The view explicitly sets `identity_verified=false` and
`radio_privileges_enabled=false`; radio-authorized count remains zero while
the security release gates are closed.


## Outbound action release gate

The collector's message submission endpoint and gateway outbox polling are
hard-disabled while privileged radio operations are closed. The gate is not
environment-overridable, and even stale queued messages are not exposed to
gateways. Gateway-reported send flags are retained only as
`reported_send_enabled`; the effective public `send_enabled` state is forced
false for gateways, nodes and channels.

This is a safety stop, not the completed authorization path. PR #16's separate
adapter/outbox implementation still needs cryptographically verified
Phonecian lease enforcement and per-action R-LINK admission before it can be
considered for transmit. PR #19 does not modify that independently owned
workstream.


## Inventory confidentiality and dashboard proxy

Unauthenticated `/api/v1/snapshot` returns only aggregate gateway, node and
traffic counts. Detailed snapshot data and the `/api/v1/gateways`,
`/api/v1/nodes`, `/api/v1/channels` and SSE `/api/v1/events` endpoints
require the room bearer token. Configure the trusted reverse proxy to inject
`Authorization: Bearer <server-side-secret>` for the private `/rlink/`
upstream. The plaintext token belongs only in the proxy's secret store; the
collector stores only its SHA-256 digest. A sample Caddy configuration is
provided in [rlink-private-proxy.Caddyfile.example](rlink-private-proxy.Caddyfile.example).
Do not expose the token to the browser or place it in an EventSource URL.

This protects the HTTP boundary only when the proxy itself is private,
HTTPS-only, and configured to overwrite client-supplied Authorization headers.
Public dashboard release remains gated until those deployment properties are
independently checked.
