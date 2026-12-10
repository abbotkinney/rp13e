import unittest
from rp13e_telemetry import MetricDefinition,encode_inner,decode_inner,TelemetryError,QUALITY_VALID,QUALITY_MISSING,QUALITY_ANOMALY
from rp13e_x256 import PeerSecurity,make_tag,decode_x256,X256Error
class TelemetryProfileTests(unittest.TestCase):
    def setUp(self):
        self.metric=MetricDefinition(7,"system.cpu","%",2)
        self.peer=PeerSecurity(10,bytes.fromhex("00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff"),1,0x12345678,0x9abcdef0,frozenset({1}))
    def test_exact_round_trip(self):
        f=encode_inner(sender_id=10,definition=self.metric,timestamp_offset_s=12,value="12.50",quality=QUALITY_VALID,sequence=3)
        self.assertEqual(len(f),13); out=decode_inner(f,{7:self.metric},session_epoch_s=1730000000)
        self.assertEqual(out["value"],"12.50"); self.assertEqual(out["timestamp"],1730000012)
    def test_missing_value(self):
        f=encode_inner(sender_id=10,definition=self.metric,timestamp_offset_s=0,value=None,quality=QUALITY_MISSING)
        self.assertIsNone(decode_inner(f,{7:self.metric},session_epoch_s=1)["value"])
    def test_precision_loss_rejected(self):
        with self.assertRaises(TelemetryError): encode_inner(sender_id=10,definition=self.metric,timestamp_offset_s=0,value="1.234")
    def test_unknown_dictionary_id_rejected(self):
        f=encode_inner(sender_id=10,definition=self.metric,timestamp_offset_s=0,value="1.00")
        with self.assertRaises(TelemetryError): decode_inner(f,{},session_epoch_s=0)
    def test_invalid_sender_and_timestamp_rejected(self):
        with self.assertRaises(TelemetryError): encode_inner(sender_id=0,definition=self.metric,timestamp_offset_s=0,value=1)
        with self.assertRaises(TelemetryError): encode_inner(sender_id=10,definition=self.metric,timestamp_offset_s=65536,value=1)
    def test_x256_authenticated_payload_round_trip(self):
        inner=encode_inner(sender_id=10,definition=self.metric,timestamp_offset_s=3,value="12.50",quality=QUALITY_VALID|QUALITY_ANOMALY,sequence=1)
        header,counter=0x43,1
        wire=bytes([header])+counter.to_bytes(2,"big")+inner+make_tag(self.peer,header,counter,inner)
        accepted=decode_x256(wire,{10:self.peer})
        out=decode_inner(accepted.inner_frame,{7:self.metric},session_epoch_s=1730000000)
        self.assertEqual(out["metric"],"system.cpu"); self.assertEqual(out["value"],"12.50")
        self.assertEqual(out["timestamp"],1730000003); self.assertEqual(out["quality"],QUALITY_VALID|QUALITY_ANOMALY)
    def test_tamper_and_replay_rejected(self):
        inner=encode_inner(sender_id=10,definition=self.metric,timestamp_offset_s=3,value="12.50")
        header,counter=0x43,1
        wire=bytes([header])+counter.to_bytes(2,"big")+inner+make_tag(self.peer,header,counter,inner)
        tampered=bytearray(wire); tampered[10]^=1
        with self.assertRaises(X256Error): decode_x256(bytes(tampered),{10:self.peer})
        self.assertEqual(self.peer.last_rx_ctr,0); decode_x256(wire,{10:self.peer})
        with self.assertRaises(X256Error): decode_x256(wire,{10:self.peer})
if __name__=="__main__": unittest.main(verbosity=2)
