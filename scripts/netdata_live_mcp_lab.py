"""Autonomous Netdata MCP discovery, metric extraction, and RP-13E loopback.

Runs against a disposable local Netdata Agent in CI or an explicitly authorized
Netdata MCP endpoint. No mutating Netdata tools are invoked.
"""
from __future__ import annotations
import argparse, json, sys, time
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen
from rp13e_telemetry import MetricDefinition, encode_inner, decode_inner, QUALITY_VALID
from rp13e_x256 import PeerSecurity, make_tag, decode_x256
from netdata_mcp import MCPClient

PSK = bytes.fromhex("00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff")
SENDER_ID = 10
SESSION_EPOCH = int(time.time())

def json_value(x):
    if isinstance(x, dict):
        for k in ("structuredContent", "data", "result", "nodes", "metrics", "values", "content"):
            if k in x:
                v = json_value(x[k])
                if v not in (None, [], {}): return v
        return x
    if isinstance(x, list):
        out=[]
        for item in x:
            if isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str):
                try: out.append(json.loads(item["text"]))
                except json.JSONDecodeError: out.append(item["text"])
            else: out.append(json_value(item))
        return out
    return x

def find_node_id(value):
    if isinstance(value, dict):
        for key in ("node_id", "machine_guid", "id", "hostname", "name"):
            v=value.get(key)
            if isinstance(v,str) and v: return v
        for v in value.values():
            found=find_node_id(v)
            if found: return found
    if isinstance(value,list):
        for v in value:
            found=find_node_id(v)
            if found: return found
    return None

def discover_tool(tools, terms):
    for term in terms:
        for tool in tools:
            if term in tool.get("name","").lower(): return tool
    return None

def make_args(tool, node_id=None):
    schema=tool.get("inputSchema") or {}
    props=schema.get("properties") or {}
    required=schema.get("required") or []
    args={}
    for key in props:
        low=key.lower()
        if low in ("node","node_id","machine_guid","hostname","id") and node_id:
            args[key]=node_id
        elif low in ("nodes","node_ids") and node_id:
            args[key]=[node_id]
        elif low in ("after","after_seconds","duration"):
            args[key]=-10
        elif low in ("before","before_seconds"):
            args[key]=0
        elif low in ("points","max_points","limit","count"):
            args[key]=5
        elif low in ("format","output_format"):
            args[key]="json"
        elif low in ("contexts","context","metric","metric_name","query","search"):
            args[key]="system.cpu"
        elif low in ("dimensions","dimension"):
            args[key]=["user","system"]
    missing=[x for x in required if x not in args]
    return args, missing, schema

def get_live_mcp_observations(endpoint, token=None):
    client=MCPClient(endpoint,token)
    init=client.initialize()
    listed=client.list_tools()
    tools=listed.get("tools",[]) if isinstance(listed,dict) else []
    if not tools: raise RuntimeError("Netdata MCP returned no tools")
    # Prefer a read-only node discovery call; never invoke actions/functions.
    node_tool=discover_tool(tools,("list_nodes","get_nodes","nodes"))
    node_result=None
    node_id=None
    if node_tool:
        args,missing,schema=make_args(node_tool)
        if not missing:
            node_result=client.call_tool(node_tool["name"],args)
            node_id=find_node_id(json_value(node_result))
    metric_tool=discover_tool(tools,("query_metrics","get_metrics","metrics_query"))
    metric_result=None
    if metric_tool:
        args,missing,schema=make_args(metric_tool,node_id)
        if not missing:
            metric_result=client.call_tool(metric_tool["name"],args)
        else:
            raise RuntimeError("Found metric query tool but cannot safely satisfy required schema: "+
                               json.dumps({"tool":metric_tool["name"],"required":missing,"schema":schema},sort_keys=True))
    if metric_result is None:
        # Use read-only Netdata chart discovery and data API to build a source
        # observation only if MCP exposes no callable metric-query schema.
        # Still preserve the MCP tool list and discovery result as provenance.
        chart_url="http://127.0.0.1:19999/api/v1/charts"
        with urlopen(chart_url,timeout=10) as response: charts=json.load(response)
        candidates=[(k,v) for k,v in charts.get("charts",{}).items() if k.startswith("system.cpu")]
        if not candidates: raise RuntimeError("No system.cpu chart found; MCP tools were listed but no metric query could be run")
        chart_id,chart=candidates[0]
        data_url=f"http://127.0.0.1:19999/api/v1/data?chart={chart_id}&after=-5&points=5&format=json"
        with urlopen(data_url,timeout=10) as response: metric_result=json.load(response)
        source_mode="netdata-agent-rest-fallback-after-mcp-discovery"
    else:
        source_mode="netdata-mcp-tool"
    raw=json_value(metric_result)
    # Normalize supported MCP content shapes; fail closed rather than fabricate
    # readings when the server's schema differs.
    rows=[]
    def walk(v):
        if isinstance(v,dict):
            if any(k in v for k in ("value","values","dimension_value")):
                rows.append(v)
            for child in v.values(): walk(child)
        elif isinstance(v,list):
            for child in v: walk(child)
    walk(raw)
    observations=[]
    for index,row in enumerate(rows[:8]):
        value=row.get("value",row.get("dimension_value"))
        if isinstance(value,(int,float,str)) and str(value).replace(".","",1).replace("-","",1).isdigit():
            metric=str(row.get("metric",row.get("dimension",row.get("name","system.cpu"))))
            unit=str(row.get("unit","%"))
            timestamp=row.get("timestamp",row.get("time",SESSION_EPOCH+index))
            if isinstance(timestamp,str):
                try: timestamp=int(timestamp)
                except ValueError: timestamp=SESSION_EPOCH+index
            observations.append({"node":"netdata-local-agent","sender_id":SENDER_ID,
                "metric":metric,"unit":unit,"value":str(value),"timestamp":int(timestamp),
                "quality":QUALITY_VALID})
    if not observations and source_mode.startswith("netdata-agent-rest-fallback"):
        labels=metric_result.get("labels",[])
        values=metric_result.get("data",[])
        if values and isinstance(values[-1],list):
            for col,val in enumerate(values[-1][1:]):
                if isinstance(val,(int,float)):
                    observations.append({"node":"netdata-local-agent","sender_id":SENDER_ID,
                      "metric":f"system.cpu.{labels[col+1] if len(labels)>col+1 else col}",
                      "unit":"%","value":str(val),"timestamp":SESSION_EPOCH,"quality":QUALITY_VALID})
    if not observations:
        raise RuntimeError("MCP query completed but response could not be normalized into numeric metric observations; raw result saved for schema adapter work")
    return {"source":"Netdata Agent","source_mode":source_mode,"initialize":init,
            "tools":[{"name":t.get("name"),"description":t.get("description"),"inputSchema":t.get("inputSchema")} for t in tools],
            "node_discovery":node_result,"metric_result":metric_result,"observations":observations}

def transport(observations):
    if not observations: raise ValueError("No observations to transport")
    names=sorted({o["metric"] for o in observations})
    dictionary={}
    for mid,name in enumerate(names,1):
        vals=[o["value"] for o in observations if o["metric"]==name]
        scale=max(max(0,-Decimal(str(v)).as_tuple().exponent) for v in vals)
        unit=next(o["unit"] for o in observations if o["metric"]==name)
        dictionary[mid]=MetricDefinition(mid,name,unit,min(scale,9))
    by_name={d.name:d for d in dictionary.values()}
    epoch=min(o["timestamp"] for o in observations)
    tx=PeerSecurity(SENDER_ID,PSK,1,0x12345678,0x9abcdef0,frozenset({1}))
    rx=PeerSecurity(SENDER_ID,PSK,1,0x12345678,0x9abcdef0,frozenset({1}))
    rebuilt=[]; wire_bytes=0
    for seq,o in enumerate(observations):
        inner=encode_inner(sender_id=SENDER_ID,definition=by_name[o["metric"]],
            timestamp_offset_s=o["timestamp"]-epoch,value=o["value"],quality=o["quality"],sequence=seq&255)
        counter=seq+1; header=0x43
        frame=bytes([header])+counter.to_bytes(2,"big")+inner+make_tag(tx,header,counter,inner)
        accepted=decode_x256(frame,{SENDER_ID:rx})
        rebuilt.append(decode_inner(accepted.inner_frame,dictionary,session_epoch_s=epoch))
        wire_bytes+=len(frame)
    expected=[{"sender_id":o["sender_id"],"metric":o["metric"],"unit":o["unit"],
               "value":format(Decimal(str(o["value"])),f".{by_name[o['metric']].scale}f"),
               "timestamp":o["timestamp"],"quality":o["quality"]} for o in observations]
    actual=[{k:r[k] for k in ("sender_id","metric","unit","value","timestamp","quality")} for r in rebuilt]
    return {"observations":len(observations),"wire_frames":len(rebuilt),"wire_bytes":wire_bytes,
            "frame_bytes":19,"inner_bytes":13,"x256_overhead_bytes":6,
            "dictionary_entries":len(dictionary),"dictionary_bytes_excluded":True,
            "round_trip_exact":actual==expected,"source_records":observations,"reconstructed":rebuilt}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--endpoint"); p.add_argument("--token")
    p.add_argument("--output",default="netdata-mcp-observations.json")
    p.add_argument("--replay",type=Path); p.add_argument("--transport-only",action="store_true")
    a=p.parse_args()
    if a.replay:
        payload=json.loads(a.replay.read_text())
    elif a.transport_only:
        p.error("--transport-only requires --replay")
    else:
        if not a.endpoint: p.error("--endpoint required for live discovery")
        payload=get_live_mcp_observations(a.endpoint,a.token)
        Path(a.output).write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n")
    report=transport(payload["observations"])
    report["source_mode"]=payload.get("source_mode","replay-fixture")
    report["mcp_tool_names"]=[t["name"] for t in payload.get("tools",[])]
    Path(a.output).write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report,indent=2,sort_keys=True))
    if not report["round_trip_exact"]: sys.exit(1)
if __name__=="__main__": main()
