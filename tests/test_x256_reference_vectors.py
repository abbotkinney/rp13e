"""Validate RP-13E experimental x256 golden-vector serialization.

This is a fixture/reference check, NOT a protocol runtime conformance test.
"""
import hashlib
import hmac
import json
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = json.loads((ROOT / "golden_vectors_x64_x256.json").read_text(encoding="utf-8"))
FIX = CORPUS["canonical_fixtures"]
X = CORPUS["x256"]


class X256ReferenceVectorTests(unittest.TestCase):
    def test_anchor_and_rpat_body_lengths_and_crc32(self):
        anchors = bytes.fromhex(FIX["anchors_body_hex"])
        rpat = bytes.fromhex(FIX["rpat_body_hex"])
        self.assertEqual(len(anchors), 24)
        self.assertEqual(f"{zlib.crc32(anchors) & 0xffffffff:08x}", FIX["anchors_crc32_hex"])
        self.assertEqual(len(rpat), FIX["rpat_body_length_octets"])
        self.assertEqual(f"{zlib.crc32(rpat) & 0xffffffff:08x}", FIX["dict_crc32_hex"])

    def test_transcript_length_and_blake2s_tag(self):
        v = X["vectors"][0]
        transcript = bytes.fromhex(v["transcript_hex"])
        psk = bytes.fromhex(X["peer_fixture"]["psk_hex"])
        self.assertEqual(len(transcript), X["mac"]["transcript_length_octets"])
        expected = hashlib.blake2s(transcript, key=psk, digest_size=3).digest()
        self.assertEqual(expected.hex(), v["tag_24_hex"])
        self.assertEqual(expected.hex(), "a809b6")

    def test_19_octet_wire_envelope_layout(self):
        v = X["vectors"][0]
        wire = bytes.fromhex(v["wire_envelope_hex"])
        self.assertEqual(len(wire), X["wire_length_octets"])
        self.assertEqual(wire[0:1].hex(), v["outer_hdr_hex"])
        self.assertEqual(int.from_bytes(wire[1:3], "big"), v["ctr_u16"])
        self.assertEqual(wire[3:16].hex(), v["inner_frame_hex"])
        self.assertEqual(wire[16:19].hex(), v["tag_24_hex"])

    def test_tampered_tag_fails_constant_time_comparison(self):
        v = X["vectors"][-1]
        psk = bytes.fromhex(X["peer_fixture"]["psk_hex"])
        expected = hashlib.blake2s(
            bytes.fromhex(v["transcript_hex"]), key=psk, digest_size=3
        ).digest()
        supplied = bytes.fromhex(v["tampered_tag_24_hex"])
        self.assertFalse(hmac.compare_digest(expected, supplied))

    def test_counter_and_profile_scope_are_explicit(self):
        self.assertEqual(X["status"], "Experimental-RF-Only")
        self.assertEqual(X["transport_scope"], ["LoRa", "Audio-FSK"])
        self.assertEqual(X["peer_fixture"]["allowed_ctx_sel"], [0, 1])
        self.assertIn("counter zero is invalid", X["mac"]["counter_policy"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
