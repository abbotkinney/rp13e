"""Dry-run adapter from semantic capability evidence to RPRL/RPFS candidates.

No policy is granted and no state transition is executed. A verified capability
still requires an explicit, reviewed mapping and approved=true before candidate
binary tables are even generated. The returned bytes are proposals only.
"""
from __future__ import annotations
try:
    from .rp13e_rules import Rule, compile_rules, parse_rules, authorize_opcode, ENTRY_COUNT
    from .rp13e_fsm import Transition, compile_fsm, parse_fsm
except ImportError:
    from rp13e_rules import Rule, compile_rules, parse_rules, authorize_opcode, ENTRY_COUNT
    from rp13e_fsm import Transition, compile_fsm, parse_fsm

def _capability_statuses(interview: dict) -> dict[str, str]:
    statuses={}
    triples=interview.get("registry",{}).get("triples",[])
    for row in triples:
        if row.get("p")=="rp13e:capability-status":
            tool=row.get("s","")
            if tool.startswith("urn:rp13e:mcp-tool:"):
                name=tool.rsplit(":",1)[-1]
                statuses["urn:rp13e:capability:"+name]=row.get("o","").rsplit(":",1)[-1]
    return statuses

def adapt_interview(interview: dict, mappings: dict | None = None) -> dict:
    """Return dry-run policy/state candidates; never writes or applies them."""
    mappings=mappings or {}
    statuses=_capability_statuses(interview)
    verified={item.get("capability") for item in interview.get("verified_capabilities",[])}
    results=[]
    for capability,status in sorted(statuses.items()):
        mapping=mappings.get(capability)
        if status!="verified" or capability not in verified:
            results.append({"capability":capability,"evidence_status":status,
                "adapter_status":"not_verified","rprl_candidate":None,"rpfs_candidate":None})
            continue
        if not isinstance(mapping,dict):
            results.append({"capability":capability,"evidence_status":status,
                "adapter_status":"review_required","rprl_candidate":None,"rpfs_candidate":None})
            continue
        if mapping.get("approved") is not True:
            results.append({"capability":capability,"evidence_status":status,
                "adapter_status":"approval_required","rprl_candidate":None,"rpfs_candidate":None})
            continue
        policy=mapping.get("rprl") or {}
        fsm=mapping.get("rpfs") or {}
        ctx_sel=int(policy["ctx_sel"])
        if not 0<=ctx_sel<ENTRY_COUNT: raise ValueError("RPRL ctx_sel must be 0..31")
        rule=Rule(int(policy["policy_id"]),int(policy["policy_flags"]),
            int(policy.get("lock_priority",0)),int(policy.get("max_tokens_per_min",0)),
            int(policy["dir_lease_ttl_s"]),int(policy.get("lock_ttl_s",0)),
            int(policy["allowed_opcode_mask"]))
        rules=[Rule() for _ in range(ENTRY_COUNT)]
        rules[ctx_sel]=rule
        rprl_blob=compile_rules(rules)
        parsed_rules=parse_rules(rprl_blob)
        opcode=int(policy["opcode"])
        peer_cap_mask=int(policy["peer_cap_mask"])
        authenticated=bool(policy.get("authenticated",False))
        if not authorize_opcode(parsed_rules[ctx_sel],peer_cap_mask,opcode,authenticated):
            raise ValueError("explicit RPRL candidate does not authorize its requested opcode")
        event_id=int(fsm["event_id"])
        if not 0x80<=event_id<=0xFF:
            raise ValueError("semantic adapter RPFS event_id must be a trusted-local event 0x80..0xFF")
        transition=Transition(int(fsm["current_state"]),event_id,
            int(fsm["next_state"]),int(fsm["variant_id"]),
            int(fsm.get("action_id",0)),int(fsm.get("action_arg",0)))
        primitive_ids=[int(x) for x in fsm.get("primitive_ids",[])]
        installed_variants=[int(x) for x in fsm["installed_variants"]]
        rpfs_blob=compile_fsm([transition],primitive_ids=primitive_ids,
            installed_variants=installed_variants)
        parse_fsm(rpfs_blob,primitive_ids=primitive_ids,
            installed_variants=installed_variants)
        results.append({"capability":capability,"evidence_status":status,
            "adapter_status":"candidate_compiled_not_applied",
            "rprl_candidate":{"ctx_sel":ctx_sel,"opcode":opcode,"table_hex":rprl_blob.hex()},
            "rpfs_candidate":{"event_id":transition.event_id,"table_hex":rpfs_blob.hex()},
            "authority_granted":False,"state_transition_executed":False})
    return {"schema":"rp13e-semantic-policy-adapter/0.1-experimental",
        "mode":"dry-run","machine_class":interview.get("machine_class"),
        "candidate_count":sum(x["adapter_status"]=="candidate_compiled_not_applied" for x in results),
        "results":results}
