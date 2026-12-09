"""Runtime tests against the shared RP-13E x256 golden corpus."""
import json
import unittest
from pathlib import Path

from rp13e_x256 import (
    PeerSecurity, X256Error, decode_x256, reject_legacy_downgrade,
    STATUS_AUTH_FAILED, STATUS_BAD_ENCODING, STATUS_PREREQ, STATUS_REPLAY,
)

ROOT = Path(__file__).resolve().parents[1]
CORPUS = json.loads((ROOT / "golden_vectors_x64_x256.json").read_text())
X = CORPUS["x256"]
FIX = X["peer_fixture"]


def peer(last_rx_ctr=0):
    return PeerSecurity(
        sender_id=FIX["sender_id"],
        psk=bytes.fromhex(FIX["psk_hex"]),
        key_epoch=FIX["key_epoch"],
        table_hash=int(FIX["table_hash_hex"], 16),
        dict_crc32=int(FIX["dict_crc32_hex"], 16),
        allowed_ctx_sel=frozenset(FIX["allowed_ctx_sel"]),
        require_rp13e=FIX["require_rp13e"],
        last_rx_ctr=last_rx_ctr,
    )


def expect_status(test, status, fn, *args):
    with test.assertRaises(X256Error) as caught:
        fn(*args)
    test.assertEqual(caught.exception.status, status)


class X256RuntimeTests(unittest.TestCase):
    def test_valid_vector_authenticates_and_advances_counter(self):
        v = X["vectors"][0]
        p = peer()
        result = decode_x256(bytes.fromhex(v["wire_envelope_hex"]), {10: p})
        self.assertEqual(result.sender_id, 10)
        self.assertEqual(result.ctx_sel, 1)
        self.assertEqual(result.counter, 1)
        self.assertEqual(result.inner_frame.hex(), v["inner_frame_hex"])
        self.assertEqual(p.last_rx_ctr, 1)

    def test_replay_vector_is_rejected(self):
        v = X["vectors"][1]
        p = peer(last_rx_ctr=v["initial_last_rx_ctr"])
        expect_status(self, STATUS_REPLAY, decode_x256,
                      bytes.fromhex(v["outer_hdr_hex"] + "0001"
                                    + v["inner_frame_hex"] + "a809b6"), {10: p})

    def test_unprovisioned_context_is_rejected_before_acceptance(self):
        v = X["vectors"][2]
        p = peer()
        envelope = bytes.fromhex(v["outer_hdr_hex"] + "0002"
                                 + v["inner_frame_hex"] + "000000")
        expect_status(self, STATUS_PREREQ, decode_x256, envelope, {10: p})
        self.assertEqual(p.last_rx_ctr, 0)

    def test_tampered_tag_fails_and_does_not_advance_counter(self):
        v = X["vectors"][-1]
        p = peer()
        envelope = bytes.fromhex(v["outer_hdr_hex"] + "0001"
                                 + v["inner_frame_hex"]
                                 + v["tampered_tag_24_hex"])
        expect_status(self, STATUS_AUTH_FAILED, decode_x256, envelope, {10: p})
        self.assertEqual(p.last_rx_ctr, 0)

    def test_sender_id_uses_opcode_specific_inner_frame_offset(self):
        from rp13e_x256 import extract_sender_id
        patch = bytes.fromhex(X["vectors"][0]["inner_frame_hex"])
        self.assertEqual(extract_sender_id(patch), 10)
        action = bytes.fromhex("220101000aff01776561746800")
        self.assertEqual(extract_sender_id(action), 10)

    def test_wrong_length_and_reserved_header_fail_closed(self):
        p = peer()
        expect_status(self, STATUS_BAD_ENCODING, decode_x256, b"short", {10: p})
        wire = bytearray.fromhex(X["vectors"][0]["wire_envelope_hex"])
        wire[0] &= 0xFE
        expect_status(self, STATUS_BAD_ENCODING, decode_x256, bytes(wire), {10: p})

    def test_legacy_frame_downgrade_is_rejected_for_protected_peer(self):
        frame = bytes.fromhex(X["vectors"][0]["inner_frame_hex"])
        expect_status(self, STATUS_AUTH_FAILED, reject_legacy_downgrade,
                      frame, {10: peer()})

    def test_unprotected_peer_can_still_use_legacy_path(self):
        p = peer()
        p.require_rp13e = False
        reject_legacy_downgrade(bytes.fromhex(X["vectors"][0]["inner_frame_hex"]), {10: p})


if __name__ == "__main__":
    unittest.main(verbosity=2)
