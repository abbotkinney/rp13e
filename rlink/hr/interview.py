"""Bounded read-only MCP capability interview; caller supplies an authorized client."""
import hashlib,json,time
ALLOWLIST=frozenset({"list_nodes","list_metrics","get_metrics_details","query_metrics"})
MAX_ATTEMPTS=3
MAX_OUTPUT_BYTES=16384
def interview(client,*,machine_id,build_id,approved,attempts=3,clock=time.time):
 if not approved:return {"schema":"rlink-hr-interview/1","machine_id":machine_id,"build_id":build_id,"status":"blocked","reason":"operator approval required","tools":[],"evidence":[]}
 if not 1<=attempts<=MAX_ATTEMPTS:raise ValueError("attempts must be 1..3")
 declared=client.list_tools();tools=[];evidence=[]
 for t in declared:
  n=t.get("name")
  if isinstance(n,str) and n:tools.append({"name":n,"status":"advertised","invoked":False,"read_only_allowlisted":n in ALLOWLIST})
 by={x["name"]:x for x in tools}
 for name in sorted(ALLOWLIST.intersection(by)):
  status="failed";detail="attempts exhausted";digest=None;used=0
  for used in range(1,attempts+1):
   try:
    raw=json.dumps(client.call_tool(name,{}),sort_keys=True,separators=(",",":"),default=str).encode()
    if len(raw)>MAX_OUTPUT_BYTES:status="blocked";detail="bounded output limit exceeded";break
    status="invoked";detail="";digest=hashlib.sha256(raw).hexdigest();break
   except PermissionError as e:status="blocked";detail=str(e)[:240];break
   except Exception as e:detail=type(e).__name__+": "+str(e)[:180]
  by[name]["status"]=status;by[name]["invoked"]=status=="invoked"
  evidence.append({"tool":name,"status":status,"attempts":used,"digest":digest,"detail":detail,"observed_at":int(clock())})
 return {"schema":"rlink-hr-interview/1","machine_id":machine_id,"build_id":build_id,"status":"completed","authority_granted":False,"lease_issued":False,"tools":sorted(tools,key=lambda x:x["name"]),"evidence":evidence,"summary":{s:sum(x["status"]==s for x in tools) for s in ("advertised","invoked","verified","blocked","failed")}}
def verify_receiver(report,receiver):
 if receiver.get("receiver_process")!="separate-python-process" or receiver.get("round_trip_exact") is not True:return report
 out=dict(report);out["receiver_evidence"]={"status":"verified","observations":int(receiver.get("observations",0))};return out
