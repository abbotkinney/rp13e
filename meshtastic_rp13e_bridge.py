"""Host-side RP-13E x256 adapter for Meshtastic PRIVATE_APP packets."""
from __future__ import annotations
from typing import Callable, Mapping, Any
from rp13e_x256 import PeerSecurity, AcceptedEnvelope, X256Error, WIRE_LEN, extract_sender_id, make_tag, decode_x256

try:
    from meshtastic import portnums_pb2
    PRIVATE_APP = portnums_pb2.PortNum.PRIVATE_APP
except ImportError:
    PRIVATE_APP = 256

class MeshtasticTransportError(ValueError):
    pass

def encode_x256(peer: PeerSecurity, outer_hdr: int, counter: int, inner_frame: bytes) -> bytes:
    if not 0 <= outer_hdr <= 255 or not 0 < counter < 65535:
        raise MeshtasticTransportError("header/counter out of range")
    if len(inner_frame) != 13 or extract_sender_id(inner_frame) != peer.sender_id:
        raise MeshtasticTransportError("13-byte frame sender_id must match provisioned peer")
    wire = bytes([outer_hdr]) + counter.to_bytes(2, "big") + inner_frame + make_tag(peer, outer_hdr, counter, inner_frame)
    if len(wire) != WIRE_LEN:
        raise AssertionError("x256 envelope must be exactly 19 bytes")
    return wire

def _payload(packet: Mapping[str, Any]):
    decoded = packet.get("decoded") or {}
    data = decoded.get("data") or {}
    value = data.get("payload", decoded.get("payload"))
    if isinstance(value, bytes):
        return value
    if isinstance(value, bytearray):
        return bytes(value)
    if isinstance(value, list) and all(isinstance(v, int) and 0 <= v <= 255 for v in value):
        return bytes(value)
    return None

class MeshtasticRP13EBridge:
    """Binds the current experimental x256 envelope to Meshtastic binary packets."""
    def __init__(self, interface, peers: Mapping[int, PeerSecurity], *, channel_index=0, on_envelope: Callable | None=None):
        self.interface = interface
        self.peers = peers
        self.channel_index = channel_index
        self.on_envelope = on_envelope
        self.accepted = 0
        self.rejected = 0
        self.last_error = None

    def send(self, peer, inner_frame, *, counter, ctx_sel, destination_id="^all", want_ack=False, hop_limit=None):
        if not 0 <= ctx_sel <= 31:
            raise MeshtasticTransportError("ctx_sel must be 0..31")
        outer_hdr = 0x41 | (ctx_sel << 1)
        envelope = encode_x256(peer, outer_hdr, counter, inner_frame)
        return self.interface.sendData(envelope, destinationId=destination_id, portNum=PRIVATE_APP,
                                       wantAck=want_ack, channelIndex=self.channel_index, hopLimit=hop_limit)

    def handle_packet(self, packet):
        decoded = packet.get("decoded") or {}
        data = decoded.get("data") or {}
        portnum = data.get("portnum", decoded.get("portnum"))
        if portnum is not None and int(portnum) != int(PRIVATE_APP):
            return None
        payload = _payload(packet)
        if payload is None or len(payload) != WIRE_LEN:
            return None
        try:
            result = decode_x256(payload, self.peers)
        except X256Error as exc:
            self.rejected += 1
            self.last_error = exc.status
            return None
        self.accepted += 1
        self.last_error = None
        if self.on_envelope:
            self.on_envelope(result, packet)
        return result

    def subscribe(self, pubsub):
        pubsub.subscribe(self._on_receive, "meshtastic.receive")
        return self

    def _on_receive(self, packet, interface=None):
        self.handle_packet(packet)
