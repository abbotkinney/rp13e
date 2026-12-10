# Authenticated SRR-1 over SX1262 / R-LINK

Status: implementation added; hardware and radio interoperability are not yet qualified.

## Security session

`srr1_peer_session` implements a two-message, mutually authenticated handshake:

1. Initiator sends a 126-byte `SRP1` hello containing protocol version, source/destination peer IDs, fresh X25519 ephemeral public key, 128-bit random challenge, and Ed25519 signature.
2. Responder verifies the initiator signature against a pinned public key resolved by peer ID, then returns a 126-byte signed response containing its own ephemeral key and fresh challenge.
3. Initiator verifies the response signature. Both sides derive X25519 shared secret and derive two directional 256-bit keys from a keyed BLAKE2b transcript KDF.
4. Application packets use XChaCha20-Poly1305. The 12-byte frame header (magic + 64-bit sequence) is authenticated as AAD. The 24-byte AEAD nonce is the initiator's fresh 128-bit challenge plus the 64-bit sequence number.
5. Receive accepts only strictly increasing authenticated sequence numbers. Gaps are permitted so a lost LoRa frame does not permanently desynchronize the peer; duplicates and older frames are rejected.

The ESP-IDF provider uses libsodium Ed25519, X25519, BLAKE2b and XChaCha20-Poly1305. There is no fallback cipher or unauthenticated downgrade. A peer-ID lookup callback must return a pinned Ed25519 public key. The local Ed25519 keypair must be provisioned by the application; this code does not generate, persist, or distribute production identity keys.

Handshake must complete before `srr1_rlink_sx1262_bind` succeeds. Raw radio send/receive helpers are used only for the two handshake messages. The resulting R-LINK transport encrypts and authenticates every application packet.

## SX1262 board adapter

ESP-IDF SPI/GPIO binding for the documented XIAO ESP32-S3 + Wio-SX1262 B2B pins:

| Signal | GPIO |
|---|---:|
| SPI SCK / MISO / MOSI | 7 / 8 / 9 |
| NSS / RESET | 41 / 42 |
| BUSY / DIO1 | 40 / 39 |
| External RF switch | 38 |

The portable SX1262 driver handles reset, BUSY waits, LoRa packet type, RF frequency, PA configuration, modulation/packet parameters, IRQ masks, buffer transfer, TX/RX, CRC rejection, and RSSI/SNR extraction. The sync word is a configurable raw 16-bit SX126x register value.

Suggested initial lab profile matching the previously documented radio settings:
- 915,000,000 Hz
- SF7
- 500 kHz bandwidth code `0x06`
- coding rate 4/5 (`1`)
- 10 dBm
- sync register value `0x0012`

This is a configuration proposal, not authorization to transmit. Confirm local spectrum rules, antenna, RF switch polarity, board revision, and radio module before enabling RF.

## R-LINK adapter

`srr1_rlink_sx1262_transport` implements the R-LINK `transport_v1` contract. It advertises direct SX126x, channel-access ownership, RSSI/SNR, a maximum application payload of 227 bytes, and the configured interface/channel-authority IDs. It intentionally does not claim fragmentation, link ACK, retry, or route selection.

The checked-in `rlink/include/rlink/transport.h` is the ABI snapshot used by this RP13E integration. Keep it synchronized with the canonical R-LINK contract when the projects are joined.

## Important boundaries

- This is a point-to-point, half-duplex LoRa adapter. It is not a complete mesh MAC or a substitute for R-LINK routing/custody logic.
- A single adapter owns the SX1262 channel-access authority. Do not attach a second independent radio scheduler to the same physical radio.
- No automatic key enrollment, rotation, revocation database, or secure-element integration is included. The peer-key lookup callback is the trust boundary.
- No live RF transmission, physical pin check, antenna check, packet interoperability test, or hardware flash operation has been performed.
- The ESP-IDF compile and host protocol tests must pass before calling the software milestone verified. Physical qualification remains a separate gate.
