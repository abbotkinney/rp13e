"""Software-loopback benchmark for normalized Netdata observations over RP-13E x256."""
from __future__ import annotations
import argparse,json,time
from decimal import Decimal
from pathlib import Path
from rp13e_telemetry import MetricDefinition,encode_inner,decode_inner,QUALITY_VALID
from rp13e_x256 import PeerSecurity,make_tag,decode_x256
FIXTURE=[
 {"node":"node-a","sender_id":10,"metric":"system.cpu","unit":"%","value":"12.50","timestamp":1730000000,"quality":1},
 {"node":"node-a","sender_id":10,"metric":"system.ram.used","unit":"MiB","value":"2048.125","timestamp":1730000001,"quality":1},
 {"node":"node-a","sender_id":10,"metric":"system.load1","unit":"load","value":"0.875","timestamp":1730000002,"quality":1},
 {"node":"node-a","sender_id":10,"metric":"netdata.anomaly","unit":"score","value":"0.92","timestamp":1730000003,"quality":5}]
def make_peer(sender):
    return PeerSecurity(sender,bytes.fromhex("00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff"),1,0x12345678,0x9abcdef0,frozenset({1}))
def run(records,iterations=1000):
    if not records: raise ValueError("no observations")
    if iterations < 1: raise ValueError("iterations must be positive")
    if iterations * len(records) > 65534: raise ValueError("x256 counter space exhausted; split the benchmark into sessions")
    senders={int(x["sender_id"]) for x in records}
    if len(senders)!=1: raise ValueError("one provisioned sender_id per batch is required")
    sender=senders.pop(); names=sorted({x["metric"] for x in records}); definitions={}
    for mid,name in enumerate(names,1):
        items=[x for x in records if x["metric"]==name]
        scales=[max(0,-Decimal(str(x["value"])).as_tuple().exponent) for x in items if x["value"] is not None]
        scale=max(scales,default=0)
        definitions[mid]=MetricDefinition(mid,name,items[0]["unit"],scale)
    by_name={d.name:d for d in definitions.values()}; epoch=min(int(x["timestamp"]) for x in records)
    source_json=json.dumps(records,separators=(",",":"),sort_keys=True).encode()
    tx=make_peer(sender); frames=[]; start=time.perf_counter()
    for it in range(iterations):
        for seq,item in enumerate(records):
            inner=encode_inner(sender_id=sender,definition=by_name[item["metric"]],timestamp_offset_s=int(item["timestamp"])-epoch,
                value=item["value"],quality=int(item.get("quality",QUALITY_VALID)),sequence=seq&255)
            hdr=0x43; ctr=(it*len(records)+seq)+1
            frames.append(bytes([hdr])+ctr.to_bytes(2,"big")+inner+make_tag(tx,hdr,ctr,inner))
    enc_s=time.perf_counter()-start; rx=make_peer(sender); decoded=[]; start=time.perf_counter()
    for wire in frames:
        accepted=decode_x256(wire,{sender:rx})
        decoded.append(decode_inner(accepted.inner_frame,definitions,session_epoch_s=epoch))
    dec_s=time.perf_counter()-start; rebuilt=[]
    for x in decoded:
        rebuilt.append({"node":records[0]["node"],"sender_id":x["sender_id"],"metric":x["metric"],"unit":x["unit"],
            "value":x["value"],"timestamp":x["timestamp"],"quality":x["quality"]})
    expected=[]
    for x in records:
        y=dict(x); y["value"]=None if y["value"] is None else format(Decimal(str(y["value"])),"f"); expected.append(y)
    count=len(frames); raw=len(source_json)*iterations; wire=sum(map(len,frames))
    return {"mode":"local-loopback-fixture" if records==FIXTURE else "provided-fixture","observations_per_batch":len(records),
      "iterations":iterations,"frames_total":count,"canonical_json_bytes":raw,"rp13e_x256_wire_bytes":wire,
      "wire_frame_bytes":19,"inner_frame_bytes":13,"x256_overhead_bytes":6,
      "wire_vs_canonical_ratio":round(wire/max(1,raw),4),"encode_frames_per_second":round(count/max(enc_s,1e-9)),
      "decode_frames_per_second":round(count/max(dec_s,1e-9)),"round_trip_exact_for_tested_fields":rebuilt==expected*iterations,
      "limitations":["Software loopback only; not UDP, radio, Meshtastic, or physical-device measurement.",
       "Metric dictionary assumed pre-provisioned at both ends; dictionary distribution excluded.",
       "Timestamp is a u16 seconds offset from shared session epoch.",
       "Numeric values must fit dictionary scale and signed int32 exactly.",
       "Opcode 0x24 is experimental and not ratified; no RP-13 v1 compatibility is implied."]}
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--fixture",type=Path); p.add_argument("--iterations",type=int,default=1000)
    a=p.parse_args(); records=json.loads(a.fixture.read_text()) if a.fixture else FIXTURE
    print(json.dumps(run(records,a.iterations),indent=2))
if __name__=="__main__": main()
