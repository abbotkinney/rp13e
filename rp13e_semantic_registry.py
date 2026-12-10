"""Experimental machine semantic registry with SPO/POS/OSP triple indexes."""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
from typing import Iterable

@dataclass(frozen=True, order=True)
class Triple:
    subject: str
    predicate: str
    object: str
    graph: str = "urn:rp13e:graph:default"

@dataclass(frozen=True)
class CapabilityEvidence:
    machine_id: str
    capability_id: str
    status: str
    evidence: tuple[str, ...] = ()
    detail: str = ""
    def __post_init__(self):
        if self.status not in {"advertised", "invoked", "verified", "blocked", "failed"}:
            raise ValueError("unsupported capability status: " + self.status)
        if self.status == "verified" and not self.evidence:
            raise ValueError("verified capability requires evidence references")

class SemanticRegistry:
    """Three covering indexes over one canonical triple set."""
    def __init__(self, triples: Iterable[Triple] = ()):
        self.triples = tuple(sorted(set(triples)))
        self.spo = tuple(sorted(self.triples, key=lambda t: (t.subject,t.predicate,t.object,t.graph)))
        self.pos = tuple(sorted(self.triples, key=lambda t: (t.predicate,t.object,t.subject,t.graph)))
        self.osp = tuple(sorted(self.triples, key=lambda t: (t.object,t.subject,t.predicate,t.graph)))
        self.dictionary = tuple(sorted({v for t in self.triples for v in
                                         (t.subject,t.predicate,t.object,t.graph)}))
        self.dictionary_ids = {term:i+1 for i,term in enumerate(self.dictionary)}
    def match(self, subject=None, predicate=None, object=None, graph=None):
        if subject is not None and predicate is not None:
            source,prefix,key=self.spo,(subject,predicate),lambda t:(t.subject,t.predicate)
        elif predicate is not None and object is not None:
            source,prefix,key=self.pos,(predicate,object),lambda t:(t.predicate,t.object)
        elif object is not None:
            source,prefix,key=self.osp,(object,),lambda t:(t.object,)
        elif subject is not None:
            source,prefix,key=self.spo,(subject,),lambda t:(t.subject,)
        elif predicate is not None:
            source,prefix,key=self.pos,(predicate,),lambda t:(t.predicate,)
        else:
            source,prefix,key=self.spo,(),lambda t:()
        return tuple(t for t in source if (not prefix or key(t)==prefix)
            and (subject is None or t.subject==subject)
            and (predicate is None or t.predicate==predicate)
            and (object is None or t.object==object)
            and (graph is None or t.graph==graph))
    def digest(self):
        payload="\n".join("\t".join((t.subject,t.predicate,t.object,t.graph)) for t in self.triples).encode()
        return sha256(payload).hexdigest()
    def as_dict(self):
        return {"schema":"rp13e-semantic-registry/0.1-experimental",
            "triple_count":len(self.triples),"dictionary_count":len(self.dictionary),
            "dictionary_sha256":self.digest(),
            "triples":[{"s":t.subject,"p":t.predicate,"o":t.object,"g":t.graph} for t in self.triples],
            "index_counts":{"SPO":len(self.spo),"POS":len(self.pos),"OSP":len(self.osp)}}

def build_netdata_registry(payload, receiver_report=None):
    machine="urn:rp13e:machine:netdata-local-agent"
    service="urn:rp13e:service:netdata-mcp"
    graph="urn:rp13e:graph:netdata-interview"
    tool_base="urn:rp13e:mcp-tool:"
    cap_base="urn:rp13e:capability:"
    triples=[
        Triple(machine,"rdf:type","urn:rp13e:class:monitoring-agent",graph),
        Triple(machine,"rp13e:exposes",service,graph),
        Triple(service,"rp13e:protocol","urn:rp13e:protocol:mcp",graph),
        Triple(service,"rp13e:class","urn:rp13e:class:telemetry-provider",graph)]
    tools=payload.get("tools",[])
    names=sorted({t.get("name") for t in tools if t.get("name")})
    for name in names:
        tool=tool_base+name
        triples.extend([Triple(service,"rp13e:advertises-tool",tool,graph),
                        Triple(tool,"rdf:type","urn:rp13e:class:mcp-tool",graph)])
    observations=payload.get("observations",[])
    metric_tool=payload.get("metric_tool","query_metrics")
    invoked=set()
    failed=set()
    blocked=set()
    for item in payload.get("tool_invocations",[]):
        name=item.get("name")
        status=item.get("status")
        if name and status=="invoked": invoked.add(name)
        elif name and status=="failed": failed.add(name)
        elif name and status=="blocked": blocked.add(name)
    if payload.get("node_discovery") is not None: invoked.add("list_nodes")
    if observations: invoked.add(metric_tool)
    evidence=[]
    for name in names:
        status=("failed" if name in failed else "blocked" if name in blocked else
                "invoked" if name in invoked else "advertised")
        refs=["mcp-tool-call:"+name] if name in invoked else []
        if name in failed: refs=["mcp-tool-failure:"+name]
        if name==metric_tool and observations and receiver_report and receiver_report.get("round_trip_exact") is True:
            status="verified"
            refs.extend(["netdata-observations:"+str(len(observations)),"rp13e-x256-roundtrip:exact"])
        tool=tool_base+name
        cap=cap_base+name
        triples.extend([Triple(tool,"rp13e:capability-status","urn:rp13e:status:"+status,graph),
                        Triple(machine,"rp13e:has-capability",cap,graph),
                        Triple(cap,"rp13e:implemented-by",tool,graph)])
        evidence.append(CapabilityEvidence(machine,cap,status,tuple(refs),
            "Status reflects discovery, invocation, and receiver evidence only."))
    metrics=sorted({o.get("metric") for o in observations if o.get("metric")})
    for metric in metrics:
        uri="urn:rp13e:metric:"+metric.replace(".","/")
        triples.extend([Triple(machine,"rp13e:observes",uri,graph),
                        Triple(uri,"rdf:type","urn:rp13e:class:telemetry-metric",graph)])
    return SemanticRegistry(triples),evidence

def interview_report(payload, receiver_report=None):
    registry,capabilities=build_netdata_registry(payload,receiver_report)
    return {
      "schema":"rp13e-machine-interview/0.1-experimental",
      "machine_class":"monitoring-agent","service_class":"telemetry-provider",
      "tool_count":len(payload.get("tools",[])),
      "observation_count":len(payload.get("observations",[])),
      "capability_status_counts":{s:sum(c.status==s for c in capabilities)
        for s in ("advertised","invoked","verified","blocked","failed")},
      "verified_capabilities":[{"capability":c.capability_id,"evidence":list(c.evidence)}
        for c in capabilities if c.status=="verified"],
      "registry":registry.as_dict(),
      "reverse_lookup_examples":{
        "tools_for_service":[t.object for t in registry.match(
          subject="urn:rp13e:service:netdata-mcp",predicate="rp13e:advertises-tool")],
        "providers_for_metric":[t.subject for t in registry.match(
          predicate="rp13e:observes",object="urn:rp13e:metric:system/cpu/user")]}}
