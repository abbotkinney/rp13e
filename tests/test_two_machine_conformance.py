import json, subprocess, sys, tempfile, unittest
from pathlib import Path
from rp13e_telemetry import MetricDefinition
from rp13e_two_machine import (MachineProfile, TrustedPeer, ConformanceError,
    build_demo_exchange, compare_manifests, encode_metric, receive_metric,
    challenge_proof, verify_challenge)
from rp13e_x256 import X256Error

ROOT=Path(__file__).resolve().parents[1]
KEY_AB=bytes.fromhex("00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff")
KEY_BA=bytes.fromhex("ffeeddccbbaa99887766554433221100ffeeddccbbaa99887766554433221100")
DEFS=(MetricDefinition(1,"system.cpu.user","%",2),)
A=MachineProfile(101,"machine-a",0x10203040,1,3,DEFS)
B=MachineProfile(202,"machine-b",0x10203040,1,3,DEFS)

class TwoMachineConformanceTests(unittest.TestCase):
    def setUp(self):
        self.trusted_a=TrustedPeer.provisioned(A,KEY_AB)
        self.trusted_b=TrustedPeer.provisioned(B,KEY_BA)

    def test_distinct_identities_and_mutual_challenge_possession(self):
        nonce=b"independent-machine-challenge"
        proof_a=challenge_proof(A,KEY_AB,nonce)
        proof_b=challenge_proof(B,KEY_BA,nonce)
        self.assertTrue(verify_challenge(A,KEY_AB,nonce,proof_a))
        self.assertTrue(verify_challenge(B,KEY_BA,nonce,proof_b))
        self.assertFalse(verify_challenge(A,KEY_BA,nonce,proof_a))
        self.assertNotEqual(A.node_id,B.node_id)

    def test_independent_machine_reconstructs_exact_metric(self):
        wire=encode_metric(A,KEY_AB,metric_id=1,value="12.34",
            timestamp_offset_s=7,counter=1)
        record=receive_metric(B,self.trusted_a,A.manifest(),wire,session_epoch_s=1800000000)
        self.assertEqual(record["sender_id"],101)
        self.assertEqual(record["value"],"12.34")
        self.assertEqual(record["timestamp"],1800000007)

    def test_wrong_key_rejected(self):
        wire=encode_metric(A,KEY_AB,metric_id=1,value="12.34",
            timestamp_offset_s=7,counter=1)
        wrong=TrustedPeer.provisioned(A,KEY_BA)
        with self.assertRaises(X256Error):
            receive_metric(B,wrong,A.manifest(),wire,session_epoch_s=1800000000)

    def test_dictionary_mismatch_rejected_before_decode(self):
        other=MachineProfile(101,"machine-a",0x10203040,1,3,
            (MetricDefinition(1,"system.memory.used","MiB",2),))
        result=compare_manifests(A,other.manifest())
        self.assertFalse(result["compatible"])
        self.assertIn("dictionary_sha256",result["mismatches"])
        wire=encode_metric(A,KEY_AB,metric_id=1,value="12.34",
            timestamp_offset_s=7,counter=1)
        with self.assertRaisesRegex(ConformanceError,"manifest mismatch"):
            receive_metric(B,self.trusted_a,other.manifest(),wire,session_epoch_s=1800000000)

    def test_receiver_local_dictionary_mismatch_rejected(self):
        changed_receiver=MachineProfile(202,"machine-b",0x10203040,1,3,
            (MetricDefinition(1,"system.memory.used","MiB",2),))
        wire=encode_metric(A,KEY_AB,metric_id=1,value="12.34",
            timestamp_offset_s=7,counter=1)
        with self.assertRaisesRegex(ConformanceError,"receiver local dictionary mismatch"):
            receive_metric(changed_receiver,self.trusted_a,A.manifest(),wire,
                session_epoch_s=1800000000)

    def test_receiver_local_table_hash_mismatch_rejected(self):
        changed_receiver=MachineProfile(202,"machine-b",0x99999999,1,3,DEFS)
        wire=encode_metric(A,KEY_AB,metric_id=1,value="12.34",
            timestamp_offset_s=7,counter=1)
        with self.assertRaisesRegex(ConformanceError,"receiver table hash mismatch"):
            receive_metric(changed_receiver,self.trusted_a,A.manifest(),wire,
                session_epoch_s=1800000000)

    def test_table_hash_and_context_mismatch_rejected(self):
        changed=MachineProfile(101,"machine-a",0x99999999,1,3,DEFS)
        self.assertIn("table_hash",compare_manifests(A,changed.manifest())["mismatches"])
        changed_ctx=MachineProfile(101,"machine-a",0x10203040,1,4,DEFS)
        self.assertIn("context_selector",compare_manifests(A,changed_ctx.manifest())["mismatches"])

    def test_tampered_frame_rejected(self):
        wire=bytearray(encode_metric(A,KEY_AB,metric_id=1,value="12.34",
            timestamp_offset_s=7,counter=1)); wire[8]^=0x40
        with self.assertRaises(X256Error):
            receive_metric(B,self.trusted_a,A.manifest(),bytes(wire),session_epoch_s=1800000000)

    def test_replay_rejected(self):
        wire=encode_metric(A,KEY_AB,metric_id=1,value="12.34",
            timestamp_offset_s=7,counter=1)
        receive_metric(B,self.trusted_a,A.manifest(),wire,session_epoch_s=1800000000)
        with self.assertRaises(X256Error):
            receive_metric(B,self.trusted_a,A.manifest(),wire,session_epoch_s=1800000000)

    def test_sender_and_receiver_must_be_distinct(self):
        wire=encode_metric(A,KEY_AB,metric_id=1,value="12.34",
            timestamp_offset_s=7,counter=1)
        with self.assertRaisesRegex(ConformanceError,"distinct"):
            receive_metric(A,self.trusted_a,A.manifest(),wire,session_epoch_s=1800000000)

    def test_separate_receiver_process(self):
        bundle=build_demo_exchange(A,B,KEY_AB)
        bundle["receiver_test_key_hex"]=KEY_AB.hex()
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/"bundle.json"; out=Path(td)/"report.json"
            src.write_text(json.dumps(bundle))
            proc=subprocess.run([sys.executable,str(ROOT/"scripts/rp13e_two_machine_receiver.py"),
                "--bundle",str(src),"--output",str(out)],capture_output=True,text=True)
            self.assertEqual(proc.returncode,0,proc.stdout+"\n"+proc.stderr)
            report=json.loads(out.read_text())
            self.assertTrue(report["distinct_identities"])
            self.assertTrue(report["challenge_proof_valid"])
            self.assertTrue(report["manifest_compatible"])
            self.assertTrue(report["round_trip_exact"])
            self.assertFalse(report["authority_granted"])
            self.assertFalse(report["state_transition_executed"])

if __name__=="__main__": unittest.main(verbosity=2)
