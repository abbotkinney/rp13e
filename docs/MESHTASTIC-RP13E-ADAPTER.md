# Meshtastic ↔ RP-13E x256 Host Adapter (Experimental)

This host-side adapter carries the existing 19-byte RP-13E x256 envelope in a Meshtastic binary application packet using PRIVATE_APP (256). It uses the Meshtastic Python client API. It does not modify firmware, radio settings, channels, or the user's live mesh.

## Wire mapping

- Meshtastic application payload: exactly 19 bytes.
- Byte 0: x256 outer header.
- Bytes 1–2: counter, big-endian.
- Bytes 3–15: 13-byte RP-13 inner frame.
- Bytes 16–18: keyed BLAKE2s-24 tag from the current experimental x256 profile.
- Port: PRIVATE_APP (256); default channel index 0; default destination broadcast (^all).

The envelope is small enough for a Meshtastic binary data packet without fragmentation. Meshtastic channel encryption is a separate transport layer; the RP-13E tag authenticates the application envelope.

## Host usage

\`\`\`python
from meshtastic.serial_interface import SerialInterface
from pubsub import pub
from rp13e_x256 import PeerSecurity
from meshtastic_rp13e_bridge import MeshtasticRP13EBridge

# Load real keys from a trusted local provisioning store; never use public test keys.
peers = {10: PeerSecurity(
    sender_id=10, psk=bytes.fromhex("...64 hex characters..."),
    key_epoch=1, table_hash=0xFB180345, dict_crc32=0x937DC353,
    allowed_ctx_sel=frozenset({0, 1}), require_rp13e=True,
)}
iface = SerialInterface()
bridge = MeshtasticRP13EBridge(iface, peers, channel_index=0,
    on_envelope=lambda env, packet: print("Authenticated:", env)).subscribe(pub)

# Explicitly enable sending only after peer provisioning and channel policy are verified:
# bridge.send(peers[10], inner_frame_13_bytes, counter=1, ctx_sel=1)
\`\`\`

## Boundaries and outstanding work

1. Host-side adapter only; no ESP32 firmware port or Android-native adapter yet.
2. Current x256 runtime authenticates with keyed BLAKE2s-24. SipHash-2-4 is a separate reference primitive and is not negotiated here.
3. Replay state in the current decoder is in-memory. Production needs durable, atomic replay-state/application commits before ACK.
4. No fragmentation is implemented; the present 19-byte envelope does not need it.
5. Other Meshtastic nodes transport or ignore this application payload; they do not become RP-13E-aware without compatible application software.
6. A host process needs exclusive USB serial access. Close the Android USB session before connecting another host client.
7. No physical radio transmission was performed as part of this repository change.

Run offline tests with:
\`\`\`sh
python -m unittest tests.test_meshtastic_rp13e_bridge -v
\`\`\`
