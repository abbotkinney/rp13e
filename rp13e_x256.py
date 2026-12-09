"""Experimental RP-13E x256 RF envelope reference runtime.

Research implementation only. This module does not implement RP-13E inner-frame
dispatch, persistence, rate limiting, or production key management.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
from typing import Dict, Mapping

WIRE_LEN = 19
INNER_LEN = 13
TAG_LEN = 3
PSK_LEN = 32
STATUS_AUTH_FAILED = "DROP_AUTH_FAILED"
STATUS_BAD_ENCODING = "DROP_BAD_ENCODING"
STATUS_BAD_ID = "DROP_BAD_ID"
STATUS_PREREQ = "DROP_PREREQ_MISMATCH"
STATUS_REPLAY = "DROP_REPLAY"


class X256Error(ValueError):
    def __init__(self, status: str):
        super().__init__(status)
        self.status = status


@dataclass
class PeerSecurity:
    sender_id: int
    psk: bytes
    key_epoch: int
    table_hash: int
    dict_crc32: int
    allowed_ctx_sel: frozenset[int]
    require_rp13e: bool = True
    last_rx_ctr: int = 0


@dataclass(frozen=True)
class AcceptedEnvelope:
    sender_id: int
    ctx_sel: int
    counter: int
    inner_frame: bytes


def _u16(value: int) -> bytes:
    return value.to_bytes(2, "big")


def _u32(value: int) -> bytes:
    return value.to_bytes(4, "big")


def mac_transcript(peer: PeerSecurity, outer_hdr: int, counter: int,
                   inner_frame: bytes) -> bytes:
    if len(inner_frame) != INNER_LEN:
        raise X256Error(STATUS_BAD_ENCODING)
    return (
        _u32(peer.key_epoch)
        + _u32(peer.table_hash)
        + _u32(peer.dict_crc32)
        + bytes((outer_hdr,))
        + _u16(counter)
        + inner_frame
    )


def make_tag(peer: PeerSecurity, outer_hdr: int, counter: int,
             inner_frame: bytes) -> bytes:
    if len(peer.psk) != PSK_LEN:
        raise X256Error(STATUS_PREREQ)
    return hashlib.blake2s(
        mac_transcript(peer, outer_hdr, counter, inner_frame),
        key=peer.psk,
        digest_size=TAG_LEN,
    ).digest()


def extract_sender_id(inner_frame: bytes) -> int:
    """Extract origin ID using the inner opcode's defined frame layout.

    The shared x256 golden corpus uses 0x23 WEB_PATCH_EX, whose sender_id
    occupies bytes 1..2. The 0x22 WEB_ACTION layout keeps sender_id at 3..4.
    """
    if len(inner_frame) != INNER_LEN:
        raise X256Error(STATUS_BAD_ENCODING)
    if inner_frame[0] == 0x23:
        return int.from_bytes(inner_frame[1:3], "big")
    if inner_frame[0] == 0x22:
        return int.from_bytes(inner_frame[3:5], "big")
    raise X256Error(STATUS_BAD_ENCODING)


def decode_x256(envelope: bytes,
                peers: Mapping[int, PeerSecurity]) -> AcceptedEnvelope:
    """Authenticate, enforce per-peer context/replay policy, then accept.

    Replay state is advanced only after a valid MAC. The caller must persist
    last_rx_ctr atomically with any application effects before acknowledging.
    """
    if len(envelope) != WIRE_LEN:
        raise X256Error(STATUS_BAD_ENCODING)

    outer_hdr = envelope[0]
    # Experimental profile marker 01 in bits 7..6; bit 0 must select
    # cleartext-inner-plus-MAC. Encrypted mode (bit 0 == 0) is reserved.
    if (outer_hdr >> 6) != 0b01 or (outer_hdr & 0x01) != 1:
        raise X256Error(STATUS_BAD_ENCODING)

    ctx_sel = (outer_hdr >> 1) & 0x1F
    counter = int.from_bytes(envelope[1:3], "big")
    if counter == 0 or counter == 0xFFFF:
        raise X256Error(STATUS_REPLAY)

    inner = envelope[3:16]
    if len(inner) != INNER_LEN:
        raise X256Error(STATUS_BAD_ENCODING)
    sender_id = extract_sender_id(inner)
    if sender_id == 0 or sender_id >= 0xFF00:
        raise X256Error(STATUS_BAD_ID)

    peer = peers.get(sender_id)
    if peer is None or peer.sender_id != sender_id or not peer.require_rp13e:
        raise X256Error(STATUS_PREREQ)
    if (len(peer.psk) != PSK_LEN or not 0 <= peer.key_epoch <= 0xFFFFFFFF
            or not 0 <= peer.table_hash <= 0xFFFFFFFF
            or not 0 <= peer.dict_crc32 <= 0xFFFFFFFF):
        raise X256Error(STATUS_PREREQ)
    if ctx_sel not in peer.allowed_ctx_sel:
        raise X256Error(STATUS_PREREQ)

    supplied_tag = envelope[16:19]
    expected_tag = make_tag(peer, outer_hdr, counter, inner)
    if not hmac.compare_digest(expected_tag, supplied_tag):
        raise X256Error(STATUS_AUTH_FAILED)

    if counter <= peer.last_rx_ctr:
        raise X256Error(STATUS_REPLAY)

    # Commit replay state only after every structural, policy, and MAC check.
    peer.last_rx_ctr = counter
    return AcceptedEnvelope(sender_id, ctx_sel, counter, inner)


def reject_legacy_downgrade(frame: bytes,
                            peers: Mapping[int, PeerSecurity]) -> None:
    """Reject a raw 13-byte v1 frame when its provisioned peer requires RP-13E."""
    if len(frame) != INNER_LEN:
        raise X256Error(STATUS_BAD_ENCODING)
    sender_id = extract_sender_id(frame)
    if sender_id == 0 or sender_id >= 0xFF00:
        raise X256Error(STATUS_BAD_ID)
    peer = peers.get(sender_id)
    if peer is not None and peer.require_rp13e:
        raise X256Error(STATUS_AUTH_FAILED)
