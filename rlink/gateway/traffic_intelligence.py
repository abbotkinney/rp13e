"""Deterministic, observation-only R-LINK traffic intelligence."""
import math, time
from datetime import datetime

def route_score(successes, failures, latency_ms=0, hops=0, age_seconds=0):
    total=max(0,int(successes))+max(0,int(failures))
    reliability=(int(successes)+1)/(total+2)  # Laplace-smoothed; unknown routes start neutral.
    latency_penalty=min(max(float(latency_ms),0)/10000.0,0.25)
    hop_penalty=min(max(int(hops),0)*0.025,0.20)
    freshness=max(0.0,1.0-min(max(float(age_seconds),0)/600.0,1.0))*0.10
    return round(max(0.0,min(1.0,reliability-latency_penalty-hop_penalty+freshness)),6)

def summarize(events, observations, routes, now=None):
    now=time.time() if now is None else float(now)
    by_transport={};by_channel={};presets={};samples=[]
    for e in events:
        transport=e.get("transport","unknown");channel=e.get("channel_id","unknown")
        row=by_transport.setdefault(transport,{"messages":0,"bytes":0,"failed":0})
        row["messages"]+=1;row["bytes"]+=int(e.get("payload_bytes",0));row["failed"]+=e.get("delivery_state")=="failed"
        key=(transport,channel)
        ch=by_channel.setdefault(key,{"transport":transport,"channel_id":channel,"messages":0,"bytes":0})
        ch["messages"]+=1;ch["bytes"]+=int(e.get("payload_bytes",0))
        if e.get("preset"):
            p=(transport,e["preset"]);presets[p]=presets.get(p,0)+1
    for e in events:
        if e.get("rssi_dbm") is not None or e.get("snr_db") is not None:
            try:age=max(0,now-datetime.fromisoformat(str(e.get("observed_at","")).replace("Z","+00:00")).timestamp())
            except ValueError:age=now
            samples.append({"transport":e.get("transport"),"channel_id":e.get("channel_id"),"rssi_dbm":e.get("rssi_dbm"),"snr_db":e.get("snr_db"),"source":"gateway-event","age_seconds":round(age,1),"fresh":age<300})
    for o in observations:
        stamp=o.get("observed_epoch")
        if stamp is None:
            try: stamp=datetime.fromisoformat(str(o.get("observed_at","")).replace("Z","+00:00")).timestamp()
            except ValueError: stamp=now
        age=max(0,now-float(stamp))
        samples.append({"transport":o.get("transport"),"channel_id":o.get("channel_id"),"rssi_dbm":o.get("rssi_dbm"),"snr_db":o.get("snr_db"),"airtime_us":o.get("airtime_us"),"age_seconds":round(age,1),"fresh":age<300})
    ranked=[]
    for r in routes:
        age=max(0,now-float(r.get("last_observed",now)))
        score=route_score(r.get("successes",0),r.get("failures",0),r.get("latency_ms",0),r.get("hops",0),age)
        ranked.append({"destination_id":r.get("destination_id"),"next_hop_id":r.get("next_hop_id"),"transport":r.get("transport"),"score":score,"age_seconds":round(age,1),"successes":r.get("successes",0),"failures":r.get("failures",0)})
    return {"transports":by_transport,"channels":sorted(by_channel.values(),key=lambda x:(-x["messages"],-x["bytes"],x["channel_id"])),"presets":[{"transport":k[0],"preset":k[1],"messages":v} for k,v in sorted(presets.items(),key=lambda x:(-x[1],x[0]))],"route_candidates":sorted(ranked,key=lambda x:(-x["score"],x["next_hop_id"] or "")),"spectrum_observations":samples,"policy_note":"Observations are not channel-clear assessments and do not authorize transmission."}
