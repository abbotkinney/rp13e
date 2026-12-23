# R-LINK Architecture v0.1

**Status:** initial architecture and adapter contract. No radio conformance is claimed.

## Purpose

R-LINK gives unified RP13 a common way to use heterogeneous transports without binding application semantics to one radio, mesh, or IP stack. It also exposes measured link conditions to routing and compression policy.

R-LINK is seven functional subsystems, not seven independent protocols:

1. **PHY / radio facts:** band and modulation configuration, MTU, airtime estimate, RSSI, SNR, radio state and hardware capabilities. It reports facts; it does not silently reconfigure regulated radios.
2. **MAC / link contract:** declares who owns channel access, framing, acknowledgement, retry, duplicate handling and fragmentation. It prevents duplicate mechanisms.
3. **Transport adapters:** Meshtastic, Reticulum/RNode, direct SX126x, Wi-Fi, Ethernet and future transports.
4. **Link intelligence:** delivery ratio, latency, airtime, congestion, energy and freshness of measurements.
5. **Routing intelligence:** reverse-pointer lookup, next-hop selection, route learning, relay eligibility, loop prevention and store-and-forward.
6. **Compression intelligence:** RP13 atom/RPEX lookup, dictionary compatibility, delta encoding, repeated-pattern recognition and encoding selection.
7. **Application gateway:** service APIs and translation between local applications, event systems, content stores and network protocols.

## Single MAC authority per interface

A physical radio interface has one channel-access authority at a time.

- Meshtastic adapter: Meshtastic owns its channel access, mesh framing, relay and any reliability it provides. R-LINK submits/receives packets through the supported interface.
- LoRaWAN adapter: LoRaWAN MAC owns its scheduling, addressing and retransmission rules. R-LINK uses the application interface.
- Reticulum over RNode: Reticulum owns its network/link behavior; RNode exposes the radio transport. R-LINK must not add a competing scheduler or duplicate reliable-delivery layer.
- Direct SX126x adapter: only when no existing stack owns the interface, a selected direct-radio MAC implementation may own channel access. Its exact policy must be specified separately.

R-LINK may still select *which* transport to use, choose message priority, decide whether an application-level retry is warranted, and learn route quality. It must not override an adapter's channel-access policy.

Each adapter must declare capabilities such as `owns_channel_access`, `provides_ack`, `provides_retry`, `provides_duplicate_suppression`, `provides_fragmentation`, `provides_route_selection`, and `max_payload_bytes`. An upper layer must not repeat a function already guaranteed by the adapter unless it is explicitly an end-to-end function with a different scope.

## Seven subsystem boundaries

```
Applications / LWeb / local services
              |
       Application Gateway
              |
 RP13E identity + admission + message semantics
              |
 Compression Intelligence
              |
 Routing Intelligence <----> Link Intelligence
              |
       Transport Adapter
              |
     MAC authority / driver
              |
             PHY
```

Identity, authentication, replay protection and admission are shared RP13 security capabilities. R-LINK consumes their admitted peer context and does not create a parallel identity system. Link CRC is not authentication. The 13-byte RP-13E inner frame remains transport-neutral; adapters may add their own outer framing without changing that inner frame.

## Reverse-pointer route learning

A reverse-pointer entry is a compact reference to a known route or route candidate, not proof that the route is currently usable. Each learned route record should include:

- destination or service identifier;
- next-hop node / adapter identifier;
- transport and interface identifier;
- path cost and last-seen time;
- observed delivery success and latency;
- MTU and relevant capability flags;
- dictionary / profile compatibility;
- expiry and provenance.

Route selection must consider freshness and observed performance, not simply the smallest pointer or shortest hop count. Do not advertise sensitive neighbor details to unauthenticated peers.

## Compression and WebGPU

The normative wire encoding must be deterministic and CPU-portable. WebGPU is an optional acceleration backend for browser/desktop workloads such as batch dictionary scoring, candidate compression evaluation, vectorized pattern matching or offline corpus analysis. It is not a protocol dependency and should not be required to encode or decode a packet. Embedded targets use the same deterministic CPU implementation. The accelerated path must produce byte-identical decisions or be restricted to advisory scoring whose final selection is verified by the CPU path.

Do not assume WebGPU is available on an ESP32-class node.

## Application gateway scope

The gateway is broader than JSON/Nostr/LWeb. It can expose:

- local service discovery and capability queries;
- request/response RPC and action dispatch;
- publish/subscribe event translation;
- device presence and reachability;
- telemetry and diagnostics;
- content-addressed blob manifests, chunk transfer and cache lookup;
- map/anchor and location-context services;
- store-and-forward inboxes and delivery receipts;
- identity enrollment, key rotation and revocation events;
- time synchronization and bounded status beacons;
- policy-controlled internet egress / protocol translation.

Gateway handlers must be locally registered, permission checked, rate limited and bounded. Service Anycast IDs identify services, not node identities. The Anycast design keeps service destinations separate from personal peer/page directory state.

## Non-goals for this milestone

- No new radio MAC protocol.
- No changes to RP-13 v00 or RP-13E frame bytes.
- No assumption that a transport supports arbitrary payload size or reliable delivery.
- No mandatory cloud service, paid host, WebGPU, Nostr relay or IP connectivity.
- No claim of hardware or cross-runtime validation.
