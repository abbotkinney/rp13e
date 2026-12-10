# RP13E federation architecture: CHIRP, reverse pointers, routing, prudence, and credits

Status: design proposal / research record (2026-12-10). This document records the architecture discussed for RP13E/R-LINK. It does not claim these subsystems are implemented or interoperable. Experimental CHIRP v0.1 is only a local session-bound capability-lease engine.

## 1. Design goals

RP13E should let heterogeneous, independently operated devices discover one another, authenticate at an appropriate level, identify the actual endpoint and content being carried, negotiate scoped rights, authorize specific actions, route data across heterogeneous and intermittent links, and record useful contributions without requiring money or a blockchain.

A node can be unknown but discoverable; an unauthenticated guest limited to public discovery; authenticated as a peer; known for a particular service or point; authorized for selected actions; a useful historical peer with recorded contributions; or suspended, expired, revoked, quarantined, or eligible to request welcome-back.

Identity is not trust; trust is not authorization; authorization is not proof of successful delivery; contribution is not permission to read payload contents.

## 2. CHIRP lifecycle

CHIRP expands to **Chirp, Handshake, Identity, Rights & Permissions**. Treat the terms as distinct protocol phases:

1. **Chirp / discovery advertisement**: compact announcement of presence, protocol versions, available transports/services, endpoint references, and coarse resource/packet capabilities. May be anonymous or pseudonymous. No private data or privileges are granted by an advertisement.
2. **Handshake / channel establishment**: negotiate a mutually supported security level and establish a protected channel when required. A low-risk public discovery exchange may be minimal; sensitive operations require a cryptographically authenticated session. Never silently downgrade a protected operation.
3. **Identity / subject and object verification**: distinguish node, device, interface, service, point/endpoint, content object, route, and issuer. Authenticate the node key where appropriate; separately validate signed service/point descriptors and content integrity/provenance. A relay's identity does not authenticate the content it carries.
4. **Rights / entitlements**: describe what a participant is eligible to receive, access, contribute, retrieve, earn, or appeal. Rights may be pending, conditional, or recorded before exercise.
5. **Permissions / participation standing**: record what the participant is allowed to do next in the federation after rights and contribution evidence are evaluated. This includes welcome-back eligibility, permission to re-advertise, claim earned credits, participate in additional groups, or request higher service tiers. These decisions may be delayed, scoped, expired, or revoked.

**Important distinction:** runtime action authorization is a separate enforcement gate. It is checked immediately before a sensitive action (for example, relay.forward or content.read). The CHIRP P stage described here is the later participation/ledger decision, not the cryptographic session handshake and not a blanket permission to perform every action.

Suggested implementation split: CHIRP advertisement and handshake exchange; identity/descriptor registry; rights and contribution evidence; post-action ledger/standing decision; and a separate runtime authorization enforcement point.

The existing srr1_chirp v0.1 lease engine does not yet implement this full lifecycle. It currently provides a session-bound local lease table and test/policy callbacks only. It does not implement canonical wire messages, object identity, remote rights exchange, or mandatory enforcement in every adapter.

## 3. Identity graph: node is not point or content

Identity records should be typed and linked, not collapsed into one node ID:

| Identity type | Meaning |
|---|---|
| Node | Cryptographic participant identity |
| Device | Hardware/software instance and attestation, if available |
| Interface | A particular radio, BLE, Wi-Fi, Ethernet, serial, or other interface |
| Service | A function offered by a participant |
| Point / endpoint | A particular logical or physical source, destination, sensor, actuator, or resource |
| Content | Exact immutable object or version being retrieved |
| Route | A route plan and the actual relay/contact history |
| Issuer | Authority that signed a descriptor, right, credential, or permission |

A device may host multiple points and services. A point may move between gateways. A content object may be copied through many relays. Use content addressing (hash + codec/version) for integrity and a separate signed descriptor for issuer/provenance, freshness, schema, and retrieval hints. A hash proves byte identity, not truth, safety, or accuracy. Content must be validated independently of the relay.

A thermostat reachable through BLE -> phone -> Wi-Fi -> gateway -> LoRa is one example of a multi-transport path. Preserve the point's identity and content provenance end-to-end while each transport hop changes.

## 4. Rights and permissions vocabulary

### Rights / entitlements

Initial right classes:
- observe: receive public discovery and advertisements;
- participate: join an explicitly public or authorized channel;
- receive: receive a named content class or stream;
- read: decrypt/read a named resource class (separate from relay);
- store: retain specified content for a defined purpose and period;
- relay: forward opaque traffic;
- contribute: offer bandwidth, storage, compute, sensing, or gateway service;
- retrieve: request content previously retained or referenced;
- earn: receive contribution credits or attestations;
- appeal: request review of a denial, suspension, or revocation.

Rights are scoped by issuer, subject, resource class, purpose, audience, validity interval, quota, and delegation rules.

### Runtime action authorization (orthogonal to CHIRP P)

These are technical action gates checked at the point of use. They are not the post-action ledger/participation permissions represented by the final CHIRP stage.

Initial action vocabulary:
- discover.advertise
- peer.handshake
- content.retrieve
- content.read
- content.cache
- relay.forward
- relay.store_carry_forward
- route.advertise
- route.select
- gateway.bridge
- service.offer
- service.consume
- ledger.submit_evidence
- ledger.claim_credit
- admin.configure
- admin.revoke

An action authorization is checked at the enforcement point immediately before the action. A relay may have relay.forward without content.read; a cache may have content.cache only for public or specifically authorized objects. A successful handshake alone grants no application authority. After the action, contribution evidence is recorded and the CHIRP P/standing decision can determine rewards, welcome-back, or future participation.

Admission states: UNKNOWN, DISCOVERED, GUEST, SESSION_AUTHENTICATED, DESCRIPTOR_VERIFIED, RIGHTS_RECORDED, PERMISSION_GRANTED, LIMITED, SUSPENDED, EXPIRED, REVOKED, QUARANTINED, APPEAL_PENDING, WELCOME_BACK_PENDING. Welcome-back means a returning peer can present prior signed history and request restoration. It does not automatically restore expired or revoked permissions.

## 5. Reverse-pointer architecture: taxonomy and safe companions

"Reverse pointer" is not one standardized mechanism. It is a family of related patterns. RP13E should define a typed reference model and use only the relevant pattern for each job.

| Pattern | Established idea | RP13E use | Boundary / caution |
|---|---|---|---|
| Back-pointer / parent pointer | Object points to parent or predecessor | Return to source descriptor, parent route, prior state | Version and scope target; define cycle rules |
| Reverse index / inverted index | Value -> objects that contain/reference it | Find peers, routes, services, or content referencing an identifier | Derived index; rebuild/check against authoritative records |
| Bidirectional graph edge | Store outgoing and incoming adjacency | Reverse-peer graph, predecessor/successor lookup | Keep direction, timestamp, provenance |
| Callback / continuation | Caller supplies a return function or continuation | Asynchronous response path, delayed completion | Authenticate context; bind nonce and request ID |
| Webhook / subscription endpoint | Producer calls a registered receiver | Delayed event delivery, ledger notification, route change | Allowlist endpoint, sign payloads, replay-protect, retry idempotently |
| Cursor / continuation token | Opaque state resumes a paginated/interrupted operation | Resume large object retrieval, registry scan, or transfer | Bind to peer, query, version, expiry; cursor is not authority |
| Content-addressed reference | Hash-derived identifier names exact content | Compact immutable object reference and integrity check | Does not say where content lives or who may read it |
| Merkle DAG / hash-linked history | Objects reference other objects by digest | Manifest history, evidence chain, content collections | Bound proof size and garbage collection |
| Cache validator / revalidation | ETag, version, modified-since, stale response validation | Ask whether cached descriptor/content changed | Cache freshness is not authorization |
| Negative cache / tombstone | Remember absence, deletion, or revocation | Avoid repeated lookup; propagate removal | Expire negative entries; tombstone must beat stale positive cache |
| Reverse-path forwarding | Forward multicast only when packet arrived on expected reverse path | Loop suppression and duplicate path control | Routing check, not identity proof |
| Source route / predecessor list | Packet carries path or root chooses route | Return path, constrained routing, diagnostics | Reveals topology and consumes bytes; authenticate metadata |
| Backpressure routing | Queue pressure influences next-hop selection | Avoid congested relays | Queue reports can be false/stale; corroborate |
| Store-carry-forward / contact plan | Retain data until a future contact | Intermittent BLE/LoRa/Wi-Fi/satellite opportunities | Requires expiry, custody, quotas, duplicate suppression |
| Inversion of control / event subscription | Callee invokes registered handler or publisher pushes events | Event-driven services and async control plane | Callback authorization is separate from callback address |

Standards and historical anchors:
- IETF Web Linking RFC 8288 defines typed links and deprecates the old rev parameter in favor of explicit relation types. Do not revive ambiguous reverse-link semantics; use typed directed relations.
- IPFS CIDs and Merkle DAGs provide content-addressed references and verifiable object graphs.
- HTTP RFC 9111 defines cache freshness and validation; use ETag/version checks as cache coordination, not permission.
- RPL RFC 6550 has storing and non-storing downward routes (in-network tables versus source routing).
- Bundle Protocol v7 RFC 9171 provides store-carry-forward, bundle expiry, fragmentation/reassembly, administrative records, and convergence-layer adapters for intermittent networks.
- RFC 6202 documents HTTP long-polling and streaming as asynchronous response patterns.

Suggested RP13E generic reference envelope: ref_type, namespace, object_id_or_digest, version, relation, context_id, issuer_id, expiry, integrity_proof.

For compact radio packets, exchange the full descriptor once; subsequent messages carry a short chirpback/reference plus dictionary/version identifier. The receiver rejects unknown, stale, ambiguous, or context-mismatched references. The authenticated frame binds both the compact pointer and its resolved semantic meaning. Never resolve a short pointer against an unauthenticated or mutable global dictionary.

Suggested typed relations: parent, previous, next, reply-to, callback, return-via, predecessor, successor, content, manifest, cached-copy, supersedes, revokes, evidence-for, route-via, peer-of, introduced-by.

"Chirpback" may remain the RP13E nickname for a compact reverse/return reference carried in a chirp exchange. It is not a secret, permission, or proof by itself.

## 6. Reverse peers and peer history

Use **peer history graph** or **reciprocal peer graph** rather than claiming "reverse peer" is a standard protocol term.

Each directed relationship records who observed whom; interface/contact; time and federation/policy; service/content class; requested and performed action; receipts/evidence and verification level; failures, timeouts, disputes, revocations; and whether the relationship was direct, introduced, or vouched for.

Do not collapse this into one global trust score. Reputation should be contextual (e.g. reliable for BLE discovery, not yet qualified for bulk relay), time-decayed, evidence-weighted, and scoped to the evaluator/federation. A peer's historical introduction is a discovery hint, not proof that the introduced peer is safe. Protect against Sybil identities, collusion, fabricated receipts, and unfair newcomer penalties.

## 7. Proof of Prudence and contribution evidence

"Proof of Prudence" is proposed RP13E terminology, not an established cryptographic primitive or widely recognized standard identified in this research. Define it as an **evidence-and-policy framework**, not a magical proof that a node is good.

Evidence classes:
- claim: node says it performed an action (weak, self-reported);
- neighbor_receipt: authenticated next-hop acceptance/custody receipt;
- relay_receipt: subsequent relay confirms receipt;
- destination_receipt: destination confirms delivery;
- storage_challenge: unpredictable challenge proves possession of a specific retained object/chunk at a particular time;
- service_measurement: bounded evidence of compute, gateway, bandwidth, or sensing work;
- correctness_proof: independently verifiable result, when available;
- policy_attestation: signed statement that a defined policy check was completed.

A forwarding receipt proves only the event it describes. A next-hop receipt does not prove end-to-end delivery. A destination receipt provides stronger delivery evidence. Correctness and usefulness require separate verification.

Proposed evidence levels:
- P0: self-asserted;
- P1: authenticated neighbor receipt;
- P2: multi-relay corroboration;
- P3: destination receipt;
- P4: independently verifiable result or quorum evidence.

A contribution record should bind a unique task/bundle ID, content digest, sender, receiver, relay step, byte/chunk range, event type, monotonic sequence or nonce, timestamp/clock quality, policy version, signatures, and evidence references. Avoid mandatory location disclosure. Prevent duplicate claims with unique task IDs and idempotent ledger entries.

A 2010 DTN incentive design (Lu et al., "Pi: A Practical Incentive Protocol for Delay Tolerant Networks") is an example of credit and reputation accounting tied to relay evidence and destination acknowledgments; it distinguishes reputation for partial cooperation from credit for completed delivery. These are precedents, not drop-in implementations.

## 8. Reward and token layers

Keep separate ledgers and types. Never silently convert reputation into money or an external blockchain asset.

| Layer | Proposed object | Transferable? | Meaning |
|---|---|---:|---|
| 0 | Contribution event | No | Signed record of work/evidence |
| 1 | Reputation attestation | No | Contextual assessment by an issuer/peer |
| 2 | Service credit | Normally no | Right to request network resources within a federation |
| 3 | Reciprocity voucher | Policy-controlled | Claim for a defined future service or quota |
| 4 | External asset receipt | Depends on external system | Optional blockchain/payment gateway record |

Non-monetary rewards can include priority during congestion; higher cache/storage quota; more relay opportunities; access to optional public services; larger transfer windows or bulk-data allowance; recognition attestations; reciprocal service credits; and ability to introduce peers or publish additional advertisements.

Recommended default: local, non-transferable, expiring service credits with explicit units (bytes delivered, storage-byte-hours, verified compute units, or service-specific quota). Keep reputation separate from spendable credits. Credits should be issued against verified evidence, capped, rate-limited, and reversible for fraud where governance permits. A node should never be required to buy tokens to send emergency or basic control traffic.

## 9. Web generations and a proposed Web4 credential

"Web1/Web2/Web3/Web4" are informal labels, not a universally agreed maturity ladder. A current IETF Internet-Draft (August 2026, individual informational submission) proposes Web4 vocabulary around independently operated, identifiable, federated nodes; it does not define a Web4 token protocol or establish a standard. Do not assume Web4 means "higher-value crypto token."

RP13E can define a Web4-style **Federated Service Credential (FSC)** or **Federated Contribution Voucher (FCV)**:
- issuer/federation ID and signing-key epoch;
- subject or pairwise pseudonymous subject;
- audience/federation;
- scope and service units;
- evidence/ledger references;
- issued-at, expiry, nonce, and redemption policy;
- transferability flag (false by default);
- optional delegation attenuation;
- revocation/status reference.

For the "if you know, you know" low-friction case, use a federation-issued credential or pairwise challenge proof with selective disclosure. A peer proves membership/eligibility without revealing every identity attribute. Do not use one universal shared secret as the federation token: compromise of one member would expose the entire group, and shared secrets make attribution and revocation difficult. A local guest can still use explicitly public services without obtaining a federation credential.

Macaroons are a useful precedent for delegated authorization with caveats that attenuate scope and constrain context. Verifiable credentials are a precedent for issuer/holder/verifier separation and selective presentation. Neither requires RP13E to adopt blockchain.

Blockchain integration, if ever needed, should be an optional settlement adapter at the edge. Keep the native RP13E ledger authoritative for local service credits and reputation. External chain assets have separate identity, custody, fees, finality, privacy, volatility, and governance assumptions. No token should be described as appreciating or valuable merely because the network grows.

## 10. Routing terminology and multi-path design

Keep **hop** as a compatibility term and simple hop-count metric, but use more precise RP13E vocabulary:
- **link**: one available adjacency between interfaces;
- **contact**: a time-bounded opportunity to communicate over a link;
- **relay step**: one forwarding action from one node/interface to another;
- **transport transition**: a gateway crossing between different transport families (e.g. BLE -> Wi-Fi);
- **path**: ordered relay steps and transport transitions;
- **path candidate**: an alternate path to the same destination;
- **contact plan**: scheduled, predicted, or opportunistic future contacts.

Route selection should be multi-constraint and time-aware, not simply lowest hop count. Candidate path attributes: availability window/confidence; effective payload/MTU; throughput/airtime; latency/jitter; loss/retransmission; queue depth/congestion; energy; channel-access/regulatory limits; fragmentation/reassembly support and buffer budget; security/trust policy at each relay; storage/custody availability and object expiry; service-credit cost/quota.

Keep several candidates: primary, alternate, emergency/control, and store-carry-forward. Recompute when links are busy, scheduled unavailable, or a route fails. Avoid route flapping with hysteresis and hold-down intervals. Use measured local conditions and bounded advertised metrics; do not trust a node's self-reported quality without validation.

## 11. Packet classes and adapter capability registry

Do not define universal small/medium/large byte thresholds independent of the route. Compute what can traverse the selected path.

Proposed packet classes:
- CHIRP_MICRO: discovery, compact acknowledgments, capability references; fit one unfragmented frame.
- DATAGRAM: one application packet that fits the effective path payload.
- SEGMENTED_OBJECT: chunked object with manifest, content digest, bounded reassembly and resume support.
- BUNDLE: store-carry-forward object with expiry, custody/receipt policy, and optional fragmentation.
- BULK_TRANSFER: scheduled sequence of bundles/chunks with quotas, checkpoints, and resumable cursors.

Effective single-frame application limit:
min(per-link max_payload - per-link encapsulation/security overhead) across every segment in the candidate path.
If any segment cannot carry the packet and overlay fragmentation/reassembly is absent, reject that path or choose another. Do not guess based on a 15 KB vs 16 KB threshold.

Each registered adapter should publish a versioned profile with at least:
- max_frame_bytes, max_application_payload_bytes, and MTU semantics;
- max_bundle_bytes or explicit unbounded/streaming indication;
- fragmentation, reassembly, and maximum reassembly buffer;
- link ACK, retry, duplicate filtering, ordering, broadcast, and route-selection capabilities;
- nominal/measured throughput, latency, loss, queue depth, and airtime estimate;
- half/full duplex and channel-access authority;
- energy/power class and sleep/contact schedule;
- security mode, encryption boundary, peer identity mapping;
- regulatory region/profile and duty-cycle/channel constraints where applicable;
- supported packet and service classes.

Do not conflate radio PHY maximum, link-layer frame maximum, adapter SDU, R-LINK envelope, and application payload. Report all separately.

### Known values from current repository inspection (not universal protocol limits)

| Adapter/profile | Current repository evidence | Meaning |
|---|---|---|
| Direct SX1262 R-LINK adapter | Advertises 227-byte application payload after 12-byte frame header and 16-byte AEAD tag | Current implementation maximum for this adapter/profile |
| Meshtastic RP13E x256 host adapter | Carries exactly a 19-byte experimental envelope; no fragmentation implemented | Current x256 mapping, not Meshtastic's general maximum |
| MeshCore | Not represented in inspected R-LINK ABI snapshot | Requires adapter profile and configuration-specific limit |
| Reticulum/RNode | Enum exists in ABI snapshot, but no complete profile is specified here | Requires adapter profile |
| KISS/AX.25 | Not represented in inspected ABI snapshot | Requires separate framing/MTU profile |
| Wi-Fi/Ethernet | ABI kinds exist, but no concrete per-adapter profile is defined here | Derive from actual interface MTU and encapsulation |

The checked-in R-LINK ABI snapshot currently exposes a single max_payload_bytes field plus nominal rate and capability flags. It is not yet rich enough to express all of the above. Extend the ABI with a versioned profile/descriptor rather than changing the meaning of the existing field in place.

Meshtastic region, modem preset, bandwidth, spreading factor, and radio settings affect real link behavior; actual payload/airtime and regional rules must be queried from active configuration and not inferred from transport name alone.

## 12. Routing and transport precedents

- RPL RFC 6550 offers storing routes (per-node downward tables) and non-storing/source-routed downward paths. RP13E can use both behind the adapter abstraction.
- Bundle Protocol v7 RFC 9171 supports intermittent connectivity, store-carry-forward, expiry, fragmentation/reassembly, and convergence-layer adapters. It is a strong reference for larger objects across opportunistic links.
- Contact-graph and opportunistic routing are useful for known schedules and unexpected contacts; maintain several possible paths and delivery deadlines.
- Backpressure/queue-aware routing can avoid congested links, but advertised queue data is advisory unless measured locally or corroborated.

## 13. Proposed implementation sequence

1. CHIRP v0.2 vocabulary and wire model: separate advertisement, handshake, identity claims, point/content descriptors, rights, permissions, and post-action evidence.
2. Identity/descriptor registry: node/device/interface/service/point/content/issuer IDs, signed descriptors, content hashes, versioning, revocation.
3. Reverse-reference registry: typed relations, chirpbacks, dictionary epochs, reverse indexes, cursor/continuation tokens, cache validation/tombstones, callback bindings.
4. R-LINK adapter capability profiles: ABI-compatible extension, adapter registration, per-link limits, packet class negotiation.
5. Path engine: multi-path/time-aware route candidates, contact windows, queue/airtime/resource constraints, alternate routes, bundle mode.
6. Prudence evidence and ledger: receipts, evidence levels, duplicate-resistant records, contextual reputation, non-monetary service credits.
7. Federation credentials: optional issuer-signed service credentials/vouchers and pairwise proof; external blockchain remains optional and isolated.
8. Conformance: cross-transport tests, spoofed point/content, stale pointer, replayed receipt, false queue, route changes, packet boundary, partial delivery, and reconnect/welcome-back tests.

## 14. Decision and action record — 2026-12-10

**Discussion captured:** CHIRP should begin with an advertisement/chirp; handshake can be minimal or cryptographically strong depending on operation; node authentication may occur during the handshake while point/content identity is separately verified afterward; rights describe entitlements; the final CHIRP permissions stage records post-action participation standing, reward eligibility, and welcome-back; runtime action authorization remains a separate gate; routes need alternate/time-dependent paths and packet-size ceilings; reverse-pointer patterns should include callbacks, webhooks, caches, reverse indexes, and historical routing forms; peer history should remember past contribution; proof of prudence should support non-monetary rewards and separate external blockchain assets.

**Proposed terminology:** CHIRP lifecycle; point identity; content identity; peer history graph; relay step/contact/path candidate; typed reverse-reference/chirpback; Proof of Prudence evidence; service credit; Federated Service Credential (FSC).

**Research findings:** Reverse pointers are a family of established patterns, not one universal primitive. Relevant standards and precedents include RFC 8288 typed links (old rev parameter deprecated), IPFS CIDs/Merkle DAGs, HTTP cache validation, RPL storing/source routes, Bundle Protocol v7 store-carry-forward, and HTTP asynchronous response patterns. A 2010 DTN incentive protocol demonstrates evidence-based relay credit and reputation. "Proof of Prudence" and a "Web4 token" are project-defined terms here, not established universal standards.

**Action taken:** Added this architecture/research record as a design document. No routing, identity registry, reward ledger, adapter ABI, or CHIRP wire code is claimed implemented by this document.

**Open implementation gates:** canonical wire schemas, governance/issuer trust model, exact adapter profiles, time/clock model, privacy rules, dispute handling, Sybil/collusion resistance, and cross-transport conformance.

## References

- IETF RFC 8288, Web Linking: https://www.rfc-editor.org/rfc/rfc8288
- IPFS Content Identifiers: https://docs.ipfs.tech/concepts/content-addressing/
- IETF RFC 9111, HTTP Caching: https://www.rfc-editor.org/rfc/rfc9111
- IETF RFC 6550, RPL: https://www.rfc-editor.org/rfc/rfc6550
- IETF RFC 9171, Bundle Protocol v7: https://www.rfc-editor.org/rfc/rfc9171
- IETF RFC 6202, Long Polling and Streaming: https://www.rfc-editor.org/rfc/rfc6202
- Lu et al., "Pi: A Practical Incentive Protocol for Delay Tolerant Networks" (2010): https://nsec.sjtu.edu.cn/publications/2010/2010%20pi.pdf
- IETF Internet-Draft, "Web4 Terminology" (individual informational submission, work in progress): https://www.ietf.org/ietf-ftp/internet-drafts/draft-jacobs-web4-terminology-00.html
- Macaroons: https://theory.stanford.edu/~ataly/Papers/macaroons.pdf


## Addendum — CHIRP P-stage clarification

The follow-up discussion clarified that the final P in CHIRP is intended to describe post-evaluation participation permissions/standing: welcome-back, eligibility to advertise again, claim ledger rewards, join additional participation tiers, or be denied re-entry. It is not intended to mean that a node receives unrestricted action permissions merely by completing the handshake. Technical action authorization remains a separate policy gate checked at the point of use. The sequence is therefore: Chirp -> Handshake -> Identity -> Rights -> contribution/action evidence -> ledger evaluation -> participation permissions/standing. The implementation's current capability leases are an action-authorization primitive, not yet the complete CHIRP P-stage ledger system.
