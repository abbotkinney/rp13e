# SRR-1 two-node persistent registry session

## Purpose and boundary

This layer is transport-independent. It does not alter the RP13 13-byte frame, x256 envelope, opcode assignments, RPFS or RPRL. The 16-bit semantic registry remains a separate namespace. No remote manifest can add executable handlers, signer keys or permissions.

## Boot

`srr1_node_boot` authenticates the selected dual-slot journal using the configured hash provider and trusted-key verifier. It returns an empty-node state when neither slot is valid, and an error for storage I/O failure. A node must not advertise a manifest unless boot validation succeeds.

## Hello wire format

The fixed 48-byte SRH1 hello is big-endian:

| Offset | Bytes | Meaning |
|---|---:|---|
| 0 | 4 | Magic `SRH1` (0x53524831) |
| 4 | 1 | Protocol major (1) |
| 5 | 3 | Reserved, must be zero |
| 8 | 4 | Manifest sequence |
| 12 | 4 | Manifest payload length |
| 16 | 32 | SHA-256 manifest digest |

Sequence and length are both zero for an empty node; the digest must then be all zero. Nonzero sequence/length identify the persisted snapshot. This hello is an application-level negotiation structure, not a replacement for the RP13 transport frame.

## Negotiation

- Exact sequence, payload length and digest: shared dictionary; no transfer needed.
- Remote sequence greater than local: request the signed manifest.
- Local sequence greater than remote: local node is ahead; do not roll back.
- Same sequence but different length/digest: conflict; fail closed.
- Unknown protocol major: reject.

## Transfer and acceptance

The sender calls `srr1_node_export`. It revalidates the active journal before emitting the payload in bounded chunks (maximum 256 bytes). The signed sequence, length, digest and signature are available from the validated manifest metadata. A transport must preserve chunk offsets and total length; incomplete transfers must not be passed to the installer.

The receiver calls `srr1_node_accept_manifest` only after reassembling a complete payload. A local peer-authorization callback must approve the remote hello. The receiver independently hashes the payload, compares the advertised digest, and calls the dual-slot installer. The installer verifies the Ed25519 signature with the local trusted key, enforces strictly increasing sequence, writes the inactive slot, reads it back and commits last. Peer authorization and signer verification are deliberately separate checks.

## Current limitations / gates

- This is a C99 transport-independent session API with a generic frame transport and bounded stream receiver, not a live radio implementation.
- A concrete transport must authenticate peer identity and bind the hello to the authenticated session; the peer callback is the enforcement point. The generic transport does not provide link encryption or authentication.
- The embedded SRB1 parser is now wired through `srr1_node_load_semantics`; it reads the authenticated active slot via bounded read-at callbacks and builds a caller-owned, fixed-capacity registry/index workspace (maximum 128 definitions). Bundles using any other serialization are rejected.
- Durable peer authorization, trust-anchor provisioning/rotation, and a non-rollbackable manifest counter remain separate production gates.
- Storage remains disabled by default in the ESP-IDF qualification image. No OTA, enrollment, radio or actuator path is enabled.
- Host C tests exercise a complete simulated node-A-to-node-B signed bundle transfer using the durable-flash fixture, plus semantic parsing/index lookup and offset-checked streaming reception. They do not simulate a live two-board link or a production flash-backed streaming sink.
