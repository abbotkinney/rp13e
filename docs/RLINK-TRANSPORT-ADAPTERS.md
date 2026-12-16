# R-LINK transport adapter behavior

This document is the contract between the common router, native protocol state machines and the gateway agent.

| Adapter | Transport ID | Channel access owner | Supported send target | Signal telemetry |
|---|---:|---|---|---|
| Meshtastic BLE / NodeLink | 1 | Meshtastic firmware | node-number unicast or configured-channel broadcast | Not exposed by the current vendored RxPacket |
| Reticulum shared instance / RNode | 2 | Reticulum stack | allowlisted destination hash over configured application/aspect | Delivery receipt RTT; interface metrics depend on the RNS host |
| MeshCore BLE / McLink | 10 | MeshCore firmware | configured channel datagram broadcast only | SNR when supplied by the companion event |
| Ham / KISS | 11 | TNC and radio firmware | configured callsign/AX.25 frame | Depends on TNC/host telemetry |
| WireGuard gateway overlay | 12 | WireGuard and OS network stack | authenticated gateway-to-gateway IP | IP overlay metrics, not RF |

## Common boundary

The Rust PacketBoundary trait exposes transport ID, interface ID, maximum payload, channel-access authority and send. Each concrete Venice adapter implements it and reports AdapterCapabilities. Both Venice adapters also implement GatewayBoundary for normalized receive events and authorized outbox requests; expired or unidentified send requests are rejected before reaching the native state machine. The adapter is not a MAC owner. validate_adapters rejects conflicting channel-access owners on the same physical interface.

## Meshtastic

MeshtasticBleAdapter wraps the existing Venice Bridge NodeLink state machine. The platform BLE host calls connected, mtu_set, from_radio, from_num, disconnected and drains next_action in order. send("@channel", ...) calls NodeLink broadcast; a hexadecimal or decimal node number calls the explicit NodeLink send_to method. Meshtastic firmware owns scheduling, ACKs and retries.

## MeshCore

MeshCoreBleAdapter wraps the existing Venice Bridge McLink state machine. It accepts only the configured channel ID and the @channel destination. The current companion protocol path is a channel datagram; this adapter deliberately rejects a peer/node destination rather than pretending the broadcast is unicast. MeshCore firmware owns scheduling and reliability.

## Reticulum/RNode

The optional Python native adapter attaches to an existing Reticulum shared instance and its configured RNode interface. It requires a destination-hash allowlist and a single configured application/aspect channel. It creates encrypted SINGLE destinations and Reticulum Links, reports PacketReceipt delivery status, and forwards inbound packets plus available RSSI/SNR. Its route key represents a Reticulum-managed destination path, not a discovered physical next-hop radio. It does not open a serial RNode device itself.

## Ham/KISS

The Rust ham adapter requires an operator-authorized callsign, emits the required identification frame with the message batch when due, and refuses cross-domain bridging from ham to encrypted/private domains. A gateway deployment still needs its own configured KISS TNC host.

## Multi-transport selection

The route learner only accepts observations from trusted, non-revoked gateways. Successful and failed end-to-end delivery observations update the backpointer and EWMA metrics. A route candidate is only eligible while fresh, unexpired, trusted, MTU-compatible and dictionary-compatible. Unknown congestion is assigned a neutral midpoint, not assumed to be zero. The common selector chooses among transports; the native adapter remains the sole MAC owner.

## Gateway send semantics

- A node ID sends unicast only when the native adapter declares it supported.
- The special destination @channel is permitted only for Meshtastic and MeshCore, and only on a channel advertised as send-enabled.
- MeshCore @channel is a group datagram, not private node delivery.
- A gateway returns custody when its native stack accepts responsibility. Only a final delivery receipt is a successful route-learning sample.
