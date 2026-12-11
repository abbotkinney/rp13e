"""Bounded read-only MCP capability interview; client must already be authorized."""
import hashlib,json,time
try:
 from .prototype.semantic_registry import Triple, SemanticRegistry, CapabilityEvidence
except ImportError:
 from prototype.semantic_registry import Triple, SemanticRegistry, CapabilityEvidence
ALLOWLIST=frozenset({"list_nodes","list_metrics","get_metrics_details","query_metrics"})
ORDER=("list_nodes","list_metrics","get_metrics_details","query_metrics")
MAX_ATTEMPTS=3
MAX_OUTPUT_BYTES=16384

def _find_node(value):
 if isinstance(value,dict):
  for k in ("node_id","machine_guid","id","hostname","name"):
   if isinstance(value.get(k),str) and value[k]:return value[k]
  for v in value.values():
   found=_find_node(v)
   if found:return found
 if isinstance(value,list):
  for v in value:
   found=_find_node(v)
   if found:return found
 return None

def _probe_args(tool,node_id=None):
 schema=tool.get("inputSchema") or tool.get("input_schema") or {}
 if not isinstance(schema,dict):return None,"invalid input schema object"
 props=schema.get("properties") or {}
 required=schema.get("required",[])
 if not isinstance(props,dict) or not isinstance(required,list) or any(not isinstance(k,str) or not k for k in required):
  return None,"invalid input schema properties/required list"
 args={}
 for key in required:
  p=props.get(key,{})
  low=key.lower()
  if low in ("node","node_id","machine_guid","hostname","id") and node_id:args[key]=node_id
  elif low in ("nodes","node_ids") and node_id:args[key]=[node_id]
  elif low in ("after","after_seconds"):args[key]=-10
  elif low in ("before","before_seconds"):args[key]=0
  elif low in ("points","max_points","limit","count"):args[key]=5
  elif low=="cardinality_limit":args[key]=10
  elif low=="time_group":args[key]="latest"
  elif low=="group_by":args[key]=["dimension"]
  elif low=="aggregation":args[key]="sum"
  elif low in ("format","output_format"):args[key]="json"
  elif low in ("context","contexts","metric","metric_name","query","search"):args[key]="system.cpu"
  elif low in ("dimensions","dimension"):args[key]=["user","system"]
  elif p.get("enum"):args[key]=p["enum"][0]
  elif "default" in p:args[key]=p["default"]
  else:return None,"no safe schema-valid probe value for required field: "+key
 return args,None

def _registry(machine_id,tools,evidence):
 safe_id=hashlib.sha256(str(machine_id).encode()).hexdigest()[:16]
 machine="urn:rp13e:machine:"+safe_id;service="urn:rp13e:service:mcp";graph="urn:rp13e:graph:hr-interview"
 triples=[Triple(machine,"rp13e:exposes",service,graph),Triple(service,"rp13e:protocol","urn:rp13e:protocol:mcp",graph)]
 by={x["tool"]:x for x in evidence};capability_evidence=[]
 for item in tools:
  name=item["name"];tool="urn:rp13e:mcp-tool:"+name;status=item["status"]
  triples.append(Triple(service,"rp13e:advertises-tool",tool,graph))
  triples.append(Triple(tool,"rp13e:capability-status","urn:rp13e:status:"+status,graph))
  ev=by.get(name,{})
  capability_evidence.append({"machine_id":safe_id,"capability_id":tool,"status":status,"evidence":[ev["digest"]] if ev.get("digest") else [],"detail":ev.get("detail","")})
  CapabilityEvidence(safe_id,tool,status,tuple([ev["digest"]] if ev.get("digest") else []),ev.get("detail",""))
 return SemanticRegistry(triples).as_dict(),capability_evidence

def interview(client,*,machine_id,build_id,approved,attempts=3,clock=time.time):
 if not approved:return {"schema":"rlink-hr-interview/1","machine_id":machine_id,"build_id":build_id,"status":"blocked","reason":"operator approval required","tools":[],"evidence":[]}
 if not 1<=attempts<=MAX_ATTEMPTS:raise ValueError("attempts must be 1..3")
 declared=client.list_tools();tools=[]
 for t in declared:
  n=t.get("name")
  if isinstance(n,str) and n:tools.append({"name":n,"schema":t.get("inputSchema") or t.get("input_schema") or {},"status":"advertised","invoked":False,"read_only_allowlisted":n in ALLOWLIST})
 by={x["name"]:x for x in tools};evidence=[];node_id=None
 for name in ORDER:
  if name not in by:continue
  args,error=_probe_args({"inputSchema":by[name]["schema"]},node_id)
  if error:
   by[name]["status"]="blocked";evidence.append({"tool":name,"status":"blocked","attempts":0,"digest":None,"detail":error,"observed_at":int(clock())});continue
  status="failed";detail="attempts exhausted";digest=None;used=0;result=None
  for used in range(1,attempts+1):
   try:
    result=client.call_tool(name,args)
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),default=str).encode()
    if len(raw)>MAX_OUTPUT_BYTES:status="blocked";detail="bounded output limit exceeded";break
    status="invoked";detail="";digest=hashlib.sha256(raw).hexdigest();break
   except PermissionError as e:status="blocked";detail=str(e)[:240];break
   except Exception as e:detail=type(e).__name__+": "+str(e)[:180]
  by[name]["status"]=status;by[name]["invoked"]=status=="invoked"
  if name=="list_nodes" and status=="invoked":node_id=_find_node(result)
  evidence.append({"tool":name,"status":status,"attempts":used,"arguments":args,"digest":digest,"detail":detail,"observed_at":int(clock())})
 registry,capability_evidence=_registry(machine_id,tools,evidence)
 return {"schema":"rlink-hr-interview/1","machine_id":machine_id,"build_id":build_id,"status":"completed","authority_granted":False,"lease_issued":False,"machine_class":"mcp-endpoint","tools":[{k:v for k,v in x.items() if k!="schema"} for x in sorted(tools,key=lambda x:x["name"])],"evidence":evidence,"registry":registry,"capability_evidence":capability_evidence,"verified_capabilities":[],"summary":{s:sum(x["status"]==s for x in tools) for s in ("advertised","invoked","verified","blocked","failed")}}
def verify_receiver(report,receiver):
 if not isinstance(receiver,dict) or receiver.get("receiver_process")!="separate-python-process" or receiver.get("round_trip_exact") is not True:return report
 # These fields are caller-reported assertions, not independent test evidence.
 # Never promote them to "verified" without a digest-bound artifact and verifier.
 try:observations=max(0,min(1000000,int(receiver.get("observations",0))))
 except (TypeError,ValueError,OverflowError):observations=0
 out=dict(report);out["receiver_evidence"]={"status":"reported","observations":observations,"verification_note":"self-reported round-trip flags are not independent verification"}
 return out
