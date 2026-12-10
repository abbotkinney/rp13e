"""Separate-process receiver for the RP13E two-machine CI exchange."""
from __future__ import annotations
import argparse, json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rp13e_telemetry import MetricDefinition
from rp13e_two_machine import MachineProfile, TrustedPeer, receive_metric, verify_challenge

def run_exchange(bundle: dict) -> dict:
    def profile(row):
        defs=tuple(MetricDefinition(int(x["metric_id"]),x["name"],x["unit"],int(x["scale"]))
                   for x in row["dictionary"])
        return MachineProfile(int(row["node_id"]),row["name"],int(row["table_hash"]),
            int(row["key_epoch"]),int(row["context_selector"]),defs)
    sender=profile(bundle["sender_manifest"])
    receiver=profile(bundle["receiver_manifest"])
    key=bytes.fromhex(bundle["receiver_test_key_hex"])
    challenge=bytes.fromhex(bundle["challenge_hex"])
    proof_ok=verify_challenge(sender,key,challenge,bundle["challenge_proof"])
    if not proof_ok: raise ValueError("sender challenge proof rejected")
    trusted=TrustedPeer.provisioned(sender,key)
    record=receive_metric(receiver,trusted,bundle["sender_manifest"],
        bytes.fromhex(bundle["wire_hex"]),session_epoch_s=int(bundle["session_epoch_s"]))
    expected=bundle["expected"]
    exact=record["sender_id"]==expected["sender_id"] and all(
        record.get(k)==expected.get(k) for k in ("metric_id","metric","unit","value","timestamp","quality","sequence"))
    return {"schema":"rp13e-two-machine-receiver-report/0.1-experimental",
        "sender_id":sender.node_id,"receiver_id":receiver.node_id,
        "distinct_identities":sender.node_id != receiver.node_id,
        "challenge_proof_valid":proof_ok,"manifest_compatible":True,
        "round_trip_exact":exact,"record":record,"authority_granted":False,
        "state_transition_executed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",required=True); p.add_argument("--output",required=True)
    a=p.parse_args(); result=run_exchange(json.loads(Path(a.bundle).read_text()))
    Path(a.output).write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result,indent=2,sort_keys=True))
    if not result["round_trip_exact"]: raise SystemExit(1)
if __name__=="__main__": main()
