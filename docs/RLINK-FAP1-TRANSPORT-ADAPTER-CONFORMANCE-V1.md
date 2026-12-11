# R-LINK FAP1 Transport Adapter Conformance Contract v1

Status: implementation contract for adapter authors; not a claim that any
physical transport or existing gateway is already integrated.

## 1. Layer ownership

The data path has two independent fragmentation layers:

1. FAP1 fragments an application message into canonical application fragments.
2. LTS1 segments one complete encoded FAP1 frame when the next transport's
   maximum payload is smaller than that frame.

The receiver reverses those operations: reassemble LTS1 first, decode FAP1
second, then pass FAP1 fragments to the application reassembler. Never feed an
LTS1 segment directly to the FAP1 decoder. Never reinterpret LTS1 segment
indexes as FAP1 fragment indexes.

FAP1 and LTS1 carry opaque bytes. Neither parses Oracle bundles, decides rights,
authorizes runtime actions, verifies signatures, encrypts, or grants federation
membership. Oracle remains the external canonical federation/governance
authority.

## 2. Adapter profile truthfulness

An adapter profile is a declaration, not an attestation. Populate its limits
from the actual configured stack/interface, including any wrapper overhead:

- `max_frame_bytes`: maximum complete LTS1 or unsegmented FAP1 frame accepted
  by the adapter boundary.
- `max_application_payload_bytes`: maximum application bytes accepted by the
  adapter; use the stricter ceiling when segmenting.
- `fragmentation` and `reassembly`: FAP1 application-fragment capabilities,
  not proof of LTS1 implementation.
- `max_reassembly_bytes`: actual bounded application reassembly budget.
- `link_ack`, `link_retry`, and `duplicate_filter`: report only behavior
  owned by the underlying stack or adapter.
- Do not advertise streaming unless the implementation actually supports it.

The LTS1 helper uses the minimum of the declared frame and application ceilings
and subtracts its 36-byte header before choosing segment payload size. Profiles
with a ceiling at or below 36 bytes cannot carry an LTS1 segment.

## 3. Required adapter behavior

A concrete FAP1 adapter implements the common send/receive-frame seam:

- Outbound frames must pass profile validation before physical send.
- Inbound frames must pass size and wire validation before FAP1 decode.
- A successful local send call means only that the adapter accepted the frame.
  It is not a link ACK, peer receipt, FAP1 completion ACK, durable custody
  receipt, or application delivery receipt.
- A missing receive frame means no frame is currently available; it is not a
  delivery failure or timeout unless the adapter's own API explicitly reports
  that condition.
- Adapter errors must remain distinguishable from conformance/codec errors.
- The adapter must preserve the bytes exactly; no payload rewriting, implicit
  JSON conversion, or authority decisions.

## 4. Existing transport-family ownership constraints

These are integration constraints derived from the current R-LINK boundary
contracts, not claims of working concrete adapters:

| Transport family | Existing owner boundary | R-LINK adapter responsibility |
| --- | --- | --- |
| Meshtastic | Meshtastic firmware/platform owns radio MAC, channel access, and its link reliability | Use the authorized packet/API boundary; do not add a competing MAC |
| MeshCore | MeshCore stack owns its radio/link behavior | Use its supported packet boundary; preserve native delivery semantics |
| Reticulum / RNode | Reticulum owns interface/link routing, retransmission, and ACK behavior | Use a connected Reticulum client; keep delivery observations distinct |
| KISS / AX.25 | Explicitly configured host/firmware channel-access authority | Require one authority per physical interface; do not infer ownership |
| Wi-Fi / Ethernet | OS/network stack owns link access; datagram vs stream semantics differ | Preserve message boundaries or explicitly frame streams before FAP1 |

The R-LINK core's single-MAC-authority validation remains mandatory. Multiple
adapters may delegate to one named platform authority; competing authorities
for one interface are rejected.

## 5. Conformance test matrix

Every concrete adapter must run the same tests against its real implementation:

1. Single FAP1 frame round-trip with byte-identical output.
2. Reject invalid profile, oversized frame, and oversized application payload
   before calling the underlying send operation.
3. LTS1 segmentation at the adapter's declared effective MTU, including the
   smallest supported payload boundary.
4. Out-of-order LTS1 receive and exact FAP1 frame reconstruction.
5. Reject malformed header, reserved flags, bad lengths, invalid geometry,
   duplicate segment, and mixed transfer identifiers.
6. Decode FAP1 only after full LTS1 reassembly; preserve FAP1 session and
   application transfer identifiers.
7. Out-of-order FAP1 fragments reassemble to the exact original application
   bytes.
8. Report local-send acceptance, link ACK, FAP1 receiver ACK, durable custody,
   and application delivery as separate events.
9. Verify quotas, expiry, and replay retention at the session/caller layer;
   the LTS1 single-transfer reassembler is deliberately not a global lifecycle
   manager.

Synthetic conformance tests establish codec and interface behavior only.
Hardware, RF, driver, modem, network-path, and interoperability claims require
separate tests on the named implementation and configuration.

## 6. Security and rollout gates

- Authenticate and bind the outer session before accepting FAP1 fragments.
- Bound the number of concurrent LTS1 reassemblers and their aggregate memory.
- Give each lower-layer transfer a fresh, nonzero transfer ID and apply
  caller-owned expiry/replay policy.
- Keep public enrollment closed until shared identity/revocation storage and
  HTTPS deployment gates are independently satisfied.
- Do not enable privileged radio operations as a side effect of adapter
  registration or conformance success.
- Keep Oracle identity, rights, revocation, and federation history external;
  the transport layer carries those records opaquely.
