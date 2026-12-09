"""Regression checks for the documented x256 pre-MAC admission order.

These tests exercise only the checked-in research decoder. They do not imply
that relay caching, backpressure, fax recovery, or radio accounting exists.
"""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import rp13e_x256
from rp13e_x256 import PeerSecurity, X256Error, decode_x256, STATUS_BAD_ENCODING, STATUS_PREREQ

ROOT = Path(__file__).resolve().parents[1]
CORPUS = json.loads((ROOT / "golden_vectors_x64_x256.json").read_text())
FIX = CORPUS["x256"]["peer_fixture"]


def make_peer():
    return PeerSecurity(
        sender_id=FIX["sender_id"],
        psk=bytes.fromhex(FIX["psk_hex"]),
        key_epoch=FIX["key_epoch"],
        table_hash=int(FIX["table_hash_hex"], 16),
        dict_crc32=int(FIX["dict_crc32_hex"], 16),
        allowed_ctx_sel=frozenset(FIX["allowed_ctx_sel"]),
        require_rp13e=FIX["require_rp13e"],
    )


def valid_envelope():
    return bytes.fromhex(CORPUS["x256"]["vectors"][0]["wire_envelope_hex"])


class SmartNodeAdmissionOrderTests(unittest.TestCase):
    def assert_rejected_before_mac(self, envelope, expected_status, peers):
        with patch.object(
            rp13e_x256, "make_tag",
            side_effect=AssertionError("MAC computation must not run for this rejection"),
        ):
            with self.assertRaises(X256Error) as caught:
                decode_x256(envelope, peers)
        self.assertEqual(caught.exception.status, expected_status)

    def test_bad_length_is_rejected_before_mac(self):
        self.assert_rejected_before_mac(b"short", STATUS_BAD_ENCODING, {10: make_peer()})

    def test_bad_profile_header_is_rejected_before_mac(self):
        wire = bytearray(valid_envelope())
        wire[0] &= 0xFE
        self.assert_rejected_before_mac(bytes(wire), STATUS_BAD_ENCODING, {10: make_peer()})

    def test_disallowed_context_is_rejected_before_mac(self):
        wire = bytearray(valid_envelope())
        # Context selector occupies header bits 1..5. Pick a value outside
        # the fixture's allowed set while preserving profile and mode bits.
        allowed = set(FIX["allowed_ctx_sel"])
        disallowed = next(value for value in range(32) if value not in allowed)
        wire[0] = (wire[0] & 0xC1) | (disallowed << 1)
        self.assert_rejected_before_mac(bytes(wire), STATUS_PREREQ, {10: make_peer()})

    def test_invalid_tag_is_checked_only_after_structural_admission(self):
        wire = bytearray(valid_envelope())
        wire[-1] ^= 0x01
        with patch.object(rp13e_x256, "make_tag", wraps=rp13e_x256.make_tag) as mac:
            with self.assertRaises(X256Error):
                decode_x256(bytes(wire), {10: make_peer()})
        mac.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
