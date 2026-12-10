import unittest
from rp13e_telemetry import MetricDefinition, encode_inner, QUALITY_VALID
from rp13e_x256 import PeerSecurity, make_tag, X256Error
from scripts.rp13e_independent_receiver import decode_bundle

PSK=bytes.fromhex("00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff")

def sample_bundle():
    definition=MetricDefinition(1,"system.cpu.user","%",2)
    inner=encode_inner(sender_id=10,definition=definition,timestamp_offset_s=3,
        value="2.50",quality=QUALITY_VALID,sequence=0)
    peer=PeerSecurity(10,PSK,1,0x12345678,0x9abcdef0,frozenset({1}))
    wire=bytes([0x43])+ (1).to_bytes(2,"big") + inner + make_tag(peer,0x43,1,inner)
    return {"schema":"rp13e-x256-independent-receiver-bundle/0.1-experimental",
        "sender_id":10,"psk_hex":PSK.hex(),"key_epoch":1,"table_hash":0x12345678,
        "dict_crc32":0x9abcdef0,"context_selector":1,"session_epoch_s":1700000000,
        "dictionary":[{"metric_id":1,"name":"system.cpu.user","unit":"%","scale":2}],
        "frames_hex":[wire.hex()],"expected_records":[{"sender_id":10,
            "metric":"system.cpu.user","unit":"%","value":"2.50",
            "timestamp":1700000003,"quality":QUALITY_VALID}]}

class IndependentReceiverTests(unittest.TestCase):
    def test_separate_receiver_reconstructs_exact_record(self):
        report=decode_bundle(sample_bundle())
        self.assertEqual(report["receiver_process"],"separate-python-process")
        self.assertTrue(report["round_trip_exact"])
        self.assertEqual(report["wire_bytes"],19)
        self.assertEqual(report["reconstructed"][0]["value"],"2.50")

    def test_tampered_frame_is_rejected(self):
        bundle=sample_bundle()
        damaged=bytearray.fromhex(bundle["frames_hex"][0]); damaged[10]^=1
        bundle["frames_hex"]=[damaged.hex()]
        with self.assertRaises(X256Error): decode_bundle(bundle)

    def test_duplicate_replay_counter_is_rejected(self):
        bundle=sample_bundle()
        bundle["frames_hex"]=[bundle["frames_hex"][0],bundle["frames_hex"][0]]
        with self.assertRaises(X256Error): decode_bundle(bundle)

if __name__=="__main__": unittest.main(verbosity=2)
