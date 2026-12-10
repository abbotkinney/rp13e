"""Independent-process decoder for experimental RP-13E x256 telemetry bundles.

The bundle carries an explicitly test-only PSK and out-of-band dictionary. This
is a CI conformance harness, not production provisioning or key management.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from rp13e_telemetry import MetricDefinition, decode_inner
from rp13e_x256 import PeerSecurity, decode_x256

def decode_bundle(bundle: dict) -> dict:
    if bundle.get("schema") != "rp13e-x256-independent-receiver-bundle/0.1-experimental":
        raise ValueError("unsupported receiver bundle schema")
    sender_id=int(bundle["sender_id"])
    dictionary={}
    for item in bundle["dictionary"]:
        definition=MetricDefinition(int(item["metric_id"]),str(item["name"]),
            str(item["unit"]),int(item.get("scale",0)))
        if definition.metric_id in dictionary:
            raise ValueError("duplicate metric dictionary ID")
        dictionary[definition.metric_id]=definition
    peer=PeerSecurity(sender_id,bytes.fromhex(bundle["psk_hex"]),
        int(bundle["key_epoch"]),int(bundle["table_hash"]),int(bundle["dict_crc32"]),
        frozenset({int(bundle["context_selector"])}))
    rebuilt=[]
    wire_bytes=0
    for encoded in bundle["frames_hex"]:
        wire=bytes.fromhex(encoded)
        accepted=decode_x256(wire,{sender_id:peer})
        rebuilt.append(decode_inner(accepted.inner_frame,dictionary,
            session_epoch_s=int(bundle["session_epoch_s"])))
        wire_bytes+=len(wire)
    fields=("sender_id","metric","unit","value","timestamp","quality")
    actual=[{key:row[key] for key in fields} for row in rebuilt]
    expected=bundle["expected_records"]
    return {"schema":"rp13e-independent-receiver-report/0.1-experimental",
        "receiver_process":"separate-python-process","observations":len(rebuilt),
        "wire_frames":len(rebuilt),"wire_bytes":wire_bytes,"frame_bytes":19,
        "inner_bytes":13,"x256_overhead_bytes":6,
        "round_trip_exact":actual==expected,"reconstructed":rebuilt}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    bundle=json.loads(Path(args.bundle).read_text())
    report=decode_bundle(bundle)
    Path(args.output).write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report,indent=2,sort_keys=True))
    if not report["round_trip_exact"]:
        raise SystemExit(1)

if __name__=="__main__":
    main()
