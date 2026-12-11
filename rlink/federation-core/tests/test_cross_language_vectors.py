"""Independent Python encoders for the Rust CHIRP federation golden vectors.

This deliberately uses only the Python standard library. It checks the
published fixed-field layouts independently of the Rust implementation.
Passing proves byte-layout agreement for these vectors, not cryptographic
authentication, transport interoperability, or production readiness.
"""
import struct
import unittest


def ident(value: int) -> bytes:
    return bytes(15) + bytes([value])


def chirp_vector() -> bytes:
    return (
        b"CHP2"
        + struct.pack(">HBB", 2, 1, 1)
        + ident(1)
        + ident(2)
        + ident(3)
        + bytes([4]) * 16
        + struct.pack(">IQQH", 0x01020304, 0x0102030405060708, 0x1112131415161718, 2)
        + ident(5)
        + ident(6)
    )


def descriptor_vector() -> bytes:
    return (
        b"DSC2"
        + struct.pack(">HBB", 1, 6, 3)
        + ident(1)
        + ident(2)
        + ident(3)
        + struct.pack(">IQQ", 0x01020304, 10, 100)
        + bytes([4]) * 32
        + struct.pack(">H", 1)
        + b"x"
    )


def reverse_reference_vector() -> bytes:
    return (
        b"RREF"
        + struct.pack(">HBB", 1, 17, 1)
        + ident(1)
        + ident(2)
        + ident(3)
        + ident(4)
        + ident(5)
        + struct.pack(">IQQ", 7, 10, 100)
    )


def adapter_profile_vector() -> bytes:
    return (
        b"APF1"
        + struct.pack(">HB", 1, 0x17)
        + ident(1)
        + struct.pack(">HIII", 0x0203, 256, 200, 1024)
    )


def contribution_evidence_vector() -> bytes:
    return (
        b"EVD1"
        + struct.pack(">HBB", 1, 4, 0)
        + ident(1)
        + ident(2)
        + bytes([3]) * 32
        + ident(4)
        + ident(5)
        + struct.pack(">IQ", 6, 7)
        + bytes([8]) * 32
    )



def application_payload_vector() -> bytes:
    return (
        b"FAP1"
        + struct.pack(">HH", 1, 0)
        + bytes([1]) * 16
        + bytes([2]) * 16
        + struct.pack(">IHHH", 5, 0, 1, 5)
        + b"hello"
    )


def lts1_segment_vector() -> bytes:
    # One LTS1 segment carrying the opaque three-byte FAP1 test payload.
    return (
        b"LTS1"
        + struct.pack(">BBH", 1, 0, 0)
        + bytes([7]) * 16
        + struct.pack(">IHHHH", 3, 0, 1, 44, 3)
        + b"abc"
    )


class CrossLanguageGoldenVectors(unittest.TestCase):
    def test_chirp_v2_matches_rust_golden_vector(self):
        expected = (
            "434850320002010100000000000000000000000000000001"
            "000000000000000000000000000000020000000000000000"
            "000000000000000304040404040404040404040404040404"
            "01020304010203040506070811121314151617180002"
            "000000000000000000000000000000050000000000000000"
            "0000000000000006"
        )
        self.assertEqual(chirp_vector().hex(), expected)
        self.assertEqual(len(chirp_vector()), 126)

    def test_dsc2_matches_rust_golden_vector(self):
        expected = (
            "445343320001060300000000000000000000000000000001"
            "000000000000000000000000000000020000000000000000"
            "000000000000000301020304000000000000000a00000000"
            "000000640404040404040404040404040404040404040404"
            "040404040404040404040404000178"
        )
        self.assertEqual(descriptor_vector().hex(), expected)
        self.assertEqual(len(descriptor_vector()), 111)

    def test_rref_matches_rust_golden_vector(self):
        expected = (
            "525245460001110100000000000000000000000000000001"
            "000000000000000000000000000000020000000000000000"
            "000000000000000300000000000000000000000000000004"
            "000000000000000000000000000000050000000700000000"
            "0000000a0000000000000064"
        )
        self.assertEqual(reverse_reference_vector().hex(), expected)
        self.assertEqual(len(reverse_reference_vector()), 108)

    def test_apf1_matches_rust_golden_vector(self):
        expected = "4150463100011700000000000000000000000000000001020300000100000000c800000400"
        self.assertEqual(adapter_profile_vector().hex(), expected)
        self.assertEqual(len(adapter_profile_vector()), 37)

    def test_fap1_matches_rust_golden_vector(self):
        expected = "464150310001000001010101010101010101010101010101020202020202020202020202020202020000000500000001000568656c6c6f"
        self.assertEqual(application_payload_vector().hex(), expected)
        self.assertEqual(len(application_payload_vector()), 55)


    def test_lts1_matches_transport_segmentation_vector(self):
        expected = (
            "4c5453310100000007070707070707070707070707070707"
            "0000000300000001002c0003616263"
        )
        self.assertEqual(lts1_segment_vector().hex(), expected)
        self.assertEqual(len(lts1_segment_vector()), 39)

    def test_evd1_matches_rust_golden_vector(self):
        expected = "45564431000104000000000000000000000000000000000100000000000000000000000000000002030303030303030303030303030303030303030303030303030303030303030300000000000000000000000000000004000000000000000000000000000000050000000600000000000000070808080808080808080808080808080808080808080808080808080808080808"
        self.assertEqual(contribution_evidence_vector().hex(), expected)
        self.assertEqual(len(contribution_evidence_vector()), 148)


if __name__ == "__main__":
    unittest.main()
