"""Autonomous Netdata MCP discovery, extraction, and RP-13E loopback."""
from __future__ import annotations
import argparse, base64, json, sys, time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rp13e_telemetry import (MetricDefinition, encode_inner, decode_inner,
    QUALITY_VALID, QUALITY_ANOMALY, QUALITY_ESTIMATED, QUALITY_MISSING)
from rp13e_x256 import PeerSecurity, make_tag, decode_x256
from netdata_mcp import MCPClient

PSK=bytes.fromhex("00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff")
SENDER_ID=10

def unwrap(x):
    if isinstance(x,dict):
        for k in ("structuredContent","data","result","nodes","metrics","values","content"):
            if k in x:
                y=unwrap(x[k])
                if y not in (None,[],{}): return y
        return x
    if isinstance(x,list):
        out=[]
        for v in x:
            if isinstance(v,dict) and v.get("type")=="text" and isinstance(v.get("text"),str):
                try: out.append(json.loads(v["text"]))
                except ValueError: out.append(v["text"])
            else: out.append(unwrap(v))
        return out
    return x

def pick_tool(tools,needles):
    return next((t for n in needles for t in tools if n in t.get("name","").lower()),None)

def args_for(tool,node=None):
    schema=tool.get("inputSchema") or {}; props=schema.get("properties") or {}; args={}
    for key in props:
        k=key.lower()
        if k in ("node","node_id","machine_guid","hostname","id") and node: args[key]=node
        elif k in ("nodes","node_ids") and node: args[key]=[node]
        elif k in ("after","after_seconds"): args[key]=-10
        elif k in ("before","before_seconds"): args[key]=0
        elif k in ("points","max_points","limit","count"): args[key]=5
        elif k=="cardinality_limit": args[key]=10
        elif k=="time_group": args[key]="latest"
        elif k=="group_by": args[key]=["dimension"]
        elif k=="aggregation": args[key]="sum"
        elif k in ("format","output_format"): args[key]="json"
        elif k in ("context","contexts","metric","metric_name","query","search"): args[key]="system.cpu"
        elif k in ("dimensions","dimension"): args[key]=["user","system"]
    missing=[k for k in schema.get("required",[]) if k not in args]
    return args,missing,schema

def find_node(value):
    if isinstance(value,dict):
        for k in ("node_id","machine_guid","id","hostname","name"):
            if isinstance(value.get(k),str) and value[k]: return value[k]
        for v in value.values():
            found=find_node(v)
            if found:return found
    if isinstance(value,list):
        for v in value:
            found=find_node(v)
            if found:return found
    return None

def parse_mcp_payload(value):
    """Decode text content blocks without flattening the labels/data container."""
    if isinstance(value,dict):
        if value.get("type")=="text" and isinstance(value.get("text"),str):
            try: return parse_mcp_payload(json.loads(value["text"]))
            except ValueError: return value
        return {k:parse_mcp_payload(v) for k,v in value.items()}
    if isinstance(value,list): return [parse_mcp_payload(v) for v in value]
    return value

def find_timeseries(value):
    if isinstance(value,dict):
        if isinstance(value.get("labels"),list) and isinstance(value.get("data"),list):
            if value["data"] and isinstance(value["data"][0],list):
                return value
        for child in value.values():
            found=find_timeseries(child)
            if found:return found
    if isinstance(value,list):
        for child in value:
            found=find_timeseries(child)
            if found:return found
    return None

def find_named(value,name):
    if isinstance(value,dict):
        if name in value: return value[name]
        for child in value.values():
            found=find_named(child,name)
            if found is not None: return found
    if isinstance(value,list):
        for child in value:
            found=find_named(child,name)
            if found is not None: return found
    return None

def parse_timestamp(ts):
    dt=datetime.fromisoformat(str(ts).replace("Z","+00:00"))
    if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())

def normalize_query_result(metric_result,node_id):
    raw=parse_mcp_payload(metric_result)
    series=find_timeseries(raw)
    if not series:
        preview=json.dumps(raw,default=str,sort_keys=True)[:5000]
        raise RuntimeError("Netdata query_metrics response has no recognized labels/data time-series structure; response preview="+preview)
    labels=series["labels"]; data=series["data"]
    db=series.get("db",{})
    dim_meta=db.get("dimensions",{})
    units=dim_meta.get("units",[]) if isinstance(dim_meta,dict) else []
    observations=[]
    for row in data:
        if not isinstance(row,list) or not row: continue
        ts=row[0]
        try: timestamp=parse_timestamp(ts)
        except (TypeError,ValueError,OverflowError): continue
        for col,cell in enumerate(row[1:],start=1):
            if col>=len(labels): break
            dimension=str(labels[col])
            if isinstance(cell,(list,tuple)):
                value=cell[0] if len(cell)>0 else None
                anomaly=float(cell[1] or 0) if len(cell)>1 else 0.0
                annotations=int(cell[2] or 0) if len(cell)>2 else 0
            else:
                value=cell; anomaly=0.0; annotations=0
            quality=QUALITY_VALID
            if anomaly>0: quality|=QUALITY_ANOMALY
            if annotations & (2|4): quality|=QUALITY_ESTIMATED
            if value is None or (annotations & 1):
                quality=(quality & ~QUALITY_VALID)|QUALITY_MISSING
                value=None
            try:
                if value is not None:
                    number=Decimal(str(value))
                    if not number.is_finite(): continue
                    value=format(number,"f")
            except Exception:
                continue
            unit_raw=units[col-1] if col-1<len(units) else db.get("units","percentage")
            unit={"percentage":"%","bytes":"B","milliseconds":"ms","seconds":"s"}.get(str(unit_raw),str(unit_raw))
            observations.append({"node":str(node_id or "netdata-local-agent"),"sender_id":SENDER_ID,
                "metric":f"system.cpu.{dimension}","unit":unit,"value":value,
                "timestamp":timestamp,"quality":quality,
                "anomaly_rate_percent":anomaly,"point_annotations_bitmap":annotations})
    # A fresh agent can expose window statistics before raw points are populated.
    # Preserve null points and add explicitly labeled averages, never fake samples.
    if not any(o["value"] is not None for o in observations):
        view=find_named(raw,"view") or {}
        dims=view.get("dimensions",{}) if isinstance(view,dict) else {}
        ids=dims.get("ids",[]); stats=dims.get("statistics",{})
        averages=stats.get("avg",[]) if isinstance(stats,dict) else []
        anomaly_rates=stats.get("anomaly_rate_percent",[]) if isinstance(stats,dict) else []
        summary_units=dims.get("units",[])
        if view.get("before") and ids and averages:
            try: summary_ts=parse_timestamp(view["before"])
            except (TypeError,ValueError,OverflowError): summary_ts=None
            if summary_ts is not None:
                for i,dimension in enumerate(ids):
                    if i>=len(averages) or averages[i] is None: continue
                    anomaly=float(anomaly_rates[i] or 0) if i<len(anomaly_rates) else 0.0
                    quality=QUALITY_VALID|QUALITY_ESTIMATED
                    if anomaly>0: quality|=QUALITY_ANOMALY
                    unit_raw=summary_units[i] if i<len(summary_units) else view.get("units","percentage")
                    unit={"percentage":"%","bytes":"B","milliseconds":"ms","seconds":"s"}.get(str(unit_raw),str(unit_raw))
                    observations.append({"node":str(node_id or "netdata-local-agent"),"sender_id":SENDER_ID,
                        "metric":f"system.cpu.{dimension}.avg","unit":unit,"value":format(Decimal(str(averages[i])),"f"),
                        "timestamp":summary_ts,"quality":quality,"anomaly_rate_percent":anomaly,
                        "point_annotations_bitmap":0,"source_aggregation":"window-average"})
    if not observations: raise RuntimeError("Netdata query returned no usable numeric, missing, or summary observations")
    return observations

def fetch_live(endpoint,token=None):
    client=MCPClient(endpoint,token); init=client.initialize()
    listed=client.list_tools(); tools=listed.get("tools",[]) if isinstance(listed,dict) else []
    if not tools: raise RuntimeError("MCP tools/list returned no tools")
    # Discovery is the first interview step; only read-only tools are called.
    node_tool=pick_tool(tools,("list_nodes","get_nodes"))
    node_result=None; node_id=None
    tool_invocations=[]
    if node_tool:
        args,missing,_=args_for(node_tool)
        if not missing:
            node_result=client.call_tool(node_tool["name"],args)
            node_id=find_node(unwrap(node_result))
            tool_invocations.append({"name":node_tool["name"],"status":"invoked","arguments":args})
    # Interview only explicitly allowlisted, read-only discovery/detail tools.
    # Arguments are bounded and derived from the exact advertised schemas.
    for safe_name in ("list_metrics","get_metrics_details"):
        safe_tool=next((t for t in tools if t.get("name")==safe_name),None)
        if not safe_tool: continue
        props=(safe_tool.get("inputSchema") or {}).get("properties") or {}
        safe_args={}
        if safe_name=="list_metrics" and "metrics" in props: safe_args["metrics"]="system.cpu"
        if safe_name=="get_metrics_details" and "metrics" in props: safe_args["metrics"]=["system.cpu"]
        if "nodes" in props and node_id: safe_args["nodes"]=[node_id]
        if "after" in props: safe_args["after"]=-10
        if "before" in props: safe_args["before"]=0
        if "cardinality_limit" in props: safe_args["cardinality_limit"]=10
        required=(safe_tool.get("inputSchema") or {}).get("required",[])
        if any(key not in safe_args for key in required):
            tool_invocations.append({"name":safe_name,"status":"blocked",
                "detail":"Required arguments could not be safely derived from the advertised schema."})
            continue
        try:
            result=client.call_tool(safe_name,safe_args)
            tool_error=isinstance(result,dict) and result.get("isError") is True
            tool_invocations.append({"name":safe_name,"status":"failed" if tool_error else "invoked",
                "arguments":safe_args,"result_present":result is not None,
                **({"detail":"MCP tool returned isError=true."} if tool_error else {})})
        except Exception as exc:
            tool_invocations.append({"name":safe_name,"status":"failed","arguments":safe_args,
                "detail":str(exc)[:500]})
    metric_tool=pick_tool(tools,("query_metrics","get_metrics","metrics_query"))
    if not metric_tool: raise RuntimeError("Netdata MCP did not advertise a recognized read-only metric query tool")
    args,missing,schema=args_for(metric_tool,node_id)
    if missing:
        raise RuntimeError("Cannot safely construct required metric-query arguments: "+json.dumps(
            {"tool":metric_tool["name"],"required":missing,"schema":schema},sort_keys=True))
    metric_result=None
    for attempt in range(4):
        candidate=client.call_tool(metric_tool["name"],args)
        if find_timeseries(parse_mcp_payload(candidate)):
            metric_result=candidate
            break
        if attempt<3: time.sleep(3)
        else:
            preview=json.dumps(parse_mcp_payload(candidate),default=str,sort_keys=True)[:5000]
            raise RuntimeError("Netdata query_metrics did not return a time-series payload after 4 read-only attempts; response preview="+preview)
    observations=normalize_query_result(metric_result,node_id)
    tool_invocations.append({"name":metric_tool["name"],"status":"invoked","arguments":args,
        "result_present":metric_result is not None})
    return {"source":"Netdata Agent MCP","source_mode":"live-netdata-mcp","initialize":init,
        "tools":[{"name":t.get("name"),"description":t.get("description"),"inputSchema":t.get("inputSchema")} for t in tools],
        "node_discovery":node_result,"tool_invocations":tool_invocations,
        "metric_tool":metric_tool["name"],"metric_arguments":args,
        "metric_result":metric_result,"observations":observations}

def transport(observations,bundle_output=None):
    if not observations: raise ValueError("no observations")
    if len(observations)>65534: raise ValueError("one x256 replay-counter session can carry at most 65,534 frames")
    names=sorted({o["metric"] for o in observations}); dictionary={}
    for mid,name in enumerate(names,1):
        vals=[Decimal(str(o["value"])) for o in observations if o["metric"]==name and o["value"] is not None]
        scale=max((max(0,-v.as_tuple().exponent) for v in vals),default=0)
        unit=next(o["unit"] for o in observations if o["metric"]==name)
        dictionary[mid]=MetricDefinition(mid,name,unit,min(scale,9))
    by_name={d.name:d for d in dictionary.values()}
    epoch=min(o["timestamp"] for o in observations)
    tx=PeerSecurity(SENDER_ID,PSK,1,0x12345678,0x9abcdef0,frozenset({1}))
    rx=PeerSecurity(SENDER_ID,PSK,1,0x12345678,0x9abcdef0,frozenset({1}))
    rebuilt=[]; wire_bytes=0; wire_frames=[]
    for seq,o in enumerate(observations):
        d=by_name[o["metric"]]
        offset=o["timestamp"]-epoch
        inner=encode_inner(sender_id=SENDER_ID,definition=d,timestamp_offset_s=offset,
            value=o["value"],quality=o["quality"],sequence=seq&255)
        header=0x43; counter=seq+1
        wire=bytes([header])+counter.to_bytes(2,"big")+inner+make_tag(tx,header,counter,inner)
        wire_frames.append(wire.hex())
        accepted=decode_x256(wire,{SENDER_ID:rx})
        rebuilt.append(decode_inner(accepted.inner_frame,dictionary,session_epoch_s=epoch))
        wire_bytes+=len(wire)
    expected=[{"sender_id":o["sender_id"],"metric":o["metric"],"unit":o["unit"],
        "value":None if o["value"] is None else format(Decimal(str(o["value"])),f".{by_name[o['metric']].scale}f"),
        "timestamp":o["timestamp"],"quality":o["quality"]} for o in observations]
    actual=[{k:r[k] for k in ("sender_id","metric","unit","value","timestamp","quality")} for r in rebuilt]
    if bundle_output:
        bundle={"schema":"rp13e-x256-independent-receiver-bundle/0.1-experimental",
            "sender_id":SENDER_ID,"psk_hex":PSK.hex(),"key_epoch":1,
            "table_hash":0x12345678,"dict_crc32":0x9abcdef0,"context_selector":1,
            "session_epoch_s":epoch,
            "dictionary":[{"metric_id":d.metric_id,"name":d.name,"unit":d.unit,"scale":d.scale}
                for d in dictionary.values()],
            "frames_hex":wire_frames,"expected_records":expected}
        Path(bundle_output).write_text(json.dumps(bundle,indent=2,sort_keys=True)+"\\n")
    return {"observations":len(observations),"wire_frames":len(rebuilt),"wire_bytes":wire_bytes,
        "frame_bytes":19,"inner_bytes":13,"x256_overhead_bytes":6,"dictionary_entries":len(dictionary),
        "dictionary_bytes_excluded":True,"round_trip_exact":actual==expected,
        "source_records":observations,"reconstructed":rebuilt}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--endpoint"); p.add_argument("--token")
    p.add_argument("--output",default="rp13e-live-report.json")
    p.add_argument("--bundle-output")
    p.add_argument("--observations-output",default="netdata-mcp-observations.json")
    p.add_argument("--replay",type=Path)
    a=p.parse_args()
    if a.replay: payload=json.loads(a.replay.read_text())
    else:
        if not a.endpoint:p.error("--endpoint is required unless --replay is used")
        payload=fetch_live(a.endpoint,a.token)
        Path(a.observations_output).write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n")
    report=transport(payload["observations"],a.bundle_output)
    report.update({"source_mode":payload.get("source_mode","replayed-observations"),
                   "mcp_tool_names":[t["name"] for t in payload.get("tools",[])],
                   "metric_tool":payload.get("metric_tool")})
    Path(a.output).write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report,indent=2,sort_keys=True))
    if not report["round_trip_exact"]:sys.exit(1)
if __name__=="__main__":main()
