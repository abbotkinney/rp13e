# L-Web Supabase Realtime transport 0.1 (draft)

## Purpose

Replace the always-on TCP listener requirement for browser-connected L-Web peers with private Supabase Realtime Broadcast channels. Keep RP13E x256 as the application frame and keep identity, replay, policy, and state-transition decisions at the receiving node. Supabase is a relay, not the protocol authority.

## Components

- Existing Supabase PostgreSQL project: existing `lweb` identity/revocation schema plus operator-provisioned `lweb.channel_members`.
- Supabase Realtime: private Broadcast topics named `lweb:mesh:<network>`.
- Supabase Edge Function `lweb-control`: short-lived, JWT-protected capability/status endpoint. It is not a persistent daemon and does not issue invitations.
- Browser/Android WebView adapter: `web/lweb-realtime-transport.ts`, using the existing Supabase project client.
- Existing RP13E receiver: validates frame MAC, manifest compatibility, replay counter, sender identity status, RPRL admission, and RPFS transition before applying data.

## Wire behavior

The transport carries the existing 19-byte RP13E x256 frame as a hex string with routing metadata:
`{ sender_node_id, receiver_node_id, wire_hex }`.

No RP13E opcode, frame size, dictionary, table hash, or envelope semantics are changed. The adapter checks only that the envelope is well-formed and exactly 19 bytes. That check is not cryptographic verification.

A successful Realtime Broadcast acknowledgement means only that the relay accepted the message. It is not a remote receiver ACK and does not mean the RP13E MAC, replay state, policy, or application handler passed.

## Authorization

- Channels are private.
- Membership is represented by `lweb.channel_members`, linking a Supabase Auth user to an already-enrolled machine node and exact topic.
- Migration creates the table and RLS policies but inserts no membership.
- Only an operator can provision membership after checking the machine identity out of band.
- The Realtime RLS policy checks the caller's `auth.uid()`, topic, and active membership for both receive and send.
- Supabase Dashboard setting "Allow public access" must be disabled before use.
- No public enrollment, anonymous membership, invitation creation, or client-side write to identity tables is enabled.

## Revocation and replay

The receiver must check the authoritative `lweb.machines.status` and its durable receiver-scoped replay counter before accepting every frame. Do not trust the sender_node_id field in the relay payload.

Realtime authorization is evaluated when a client joins and cached for the connection. Membership revocation prevents future joins/reauthorization, but may not terminate an already established channel immediately. For urgent revocation, the receiver must reject frames based on the current identity/revocation state; channel disconnection is a separate operational action. This adapter does not claim instant global disconnect.

## Limits and operating assumptions

- Supabase Free Realtime currently documents 200 concurrent connections and 100 messages/second; actual quota and usage must be checked in the project dashboard.
- Broadcast is a best-effort relay. The app must implement reconnect, bounded queues, replay-safe retransmission, and application-level acknowledgement separately.
- Supabase Edge Functions have a 150-second Free-plan wall-clock limit and are not used as persistent WebSocket daemons in this design.
- No offline delivery is implied. Nodes must reconnect and resynchronize from durable state.
- This is not equivalent to a continuously running TCP mesh, and does not provide direct peer-to-peer transport.

## Deployment gates

1. Review this draft and the migration.
2. Confirm Supabase Realtime "Allow public access" is disabled.
3. Provision Auth identities and channel memberships manually; do not enable public enrollment.
4. Add client configuration using the existing project URL and publishable key (never a secret/service-role key).
5. Deploy `lweb-control` with JWT verification enabled only after review.
6. Test two authenticated clients, wrong-topic rejection, revoked membership, malformed frames, MAC tampering, replay, reconnect, and relay overload.
7. Keep the existing TCP runtime and PR #10 unmerged until the Realtime path has passed equivalent conformance checks.

## Status

Source implementation is on draft branch `runtime/lweb-supabase-realtime-v0.1` and draft PR #12. The membership migration was applied to the existing Supabase project as migration `20261210070826` and verified: table exists, RLS is enabled, both private Broadcast policies exist, and membership count is zero. No Edge Function has been deployed, no channel membership has been inserted, no Realtime project setting has been changed, and no enrollment has been opened. GitHub Actions passed 7 Deno tests and the browser transport type-check.
