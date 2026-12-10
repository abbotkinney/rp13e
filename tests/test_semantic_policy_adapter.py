import unittest
from rp13e_rules import parse_rules
from rp13e_fsm import parse_fsm
from rp13e_semantic_policy_adapter import adapt_interview

CAP="urn:rp13e:capability:query_metrics"

def interview(status="verified"):
    return {"machine_class":"monitoring-agent",
        "verified_capabilities":[{"capability":CAP}] if status=="verified" else [],
        "registry":{"triples":[{"s":"urn:rp13e:mcp-tool:query_metrics",
            "p":"rp13e:capability-status","o":"urn:rp13e:status:"+status}]}}

def mapping(approved=True):
    return {"approved":approved,
        "rprl":{"ctx_sel":3,"policy_id":7,"policy_flags":1,"lock_priority":0,
            "max_tokens_per_min":12,"dir_lease_ttl_s":60,"lock_ttl_s":0,
            "allowed_opcode_mask":1<<0x24,"peer_cap_mask":1<<0x24,
            "opcode":0x24,"authenticated":True},
        "rpfs":{"current_state":0,"event_id":0x80,"next_state":1,"variant_id":0,
            "action_id":0,"action_arg":0,"primitive_ids":[],"installed_variants":[0]}}

class SemanticPolicyAdapterTests(unittest.TestCase):
    def test_verified_capability_without_mapping_is_review_only(self):
        result=adapt_interview(interview())
        self.assertEqual(result["results"][0]["adapter_status"],"review_required")
        self.assertIsNone(result["results"][0]["rprl_candidate"])
        self.assertEqual(result["candidate_count"],0)

    def test_mapping_does_not_bypass_explicit_approval(self):
        result=adapt_interview(interview(),{CAP:mapping(False)})
        self.assertEqual(result["results"][0]["adapter_status"],"approval_required")
        self.assertEqual(result["candidate_count"],0)

    def test_unverified_capability_never_compiles_policy(self):
        result=adapt_interview(interview("advertised"),{CAP:mapping(True)})
        self.assertEqual(result["results"][0]["adapter_status"],"not_verified")
        self.assertIsNone(result["results"][0]["rpfs_candidate"])

    def test_approved_mapping_compiles_candidates_but_grants_nothing(self):
        result=adapt_interview(interview(),{CAP:mapping(True)})
        row=result["results"][0]
        self.assertEqual(row["adapter_status"],"candidate_compiled_not_applied")
        self.assertFalse(row["authority_granted"])
        self.assertFalse(row["state_transition_executed"])
        rules=parse_rules(bytes.fromhex(row["rprl_candidate"]["table_hex"]))
        self.assertEqual(rules[3].policy_id,7)
        transitions=parse_fsm(bytes.fromhex(row["rpfs_candidate"]["table_hex"]),
            primitive_ids=[],installed_variants=[0])
        self.assertEqual(transitions[0].event_id,0x80)

    def test_rejects_rprl_candidate_that_does_not_authorize_opcode(self):
        config=mapping(True); config["rprl"]["peer_cap_mask"]=0
        with self.assertRaises(ValueError): adapt_interview(interview(),{CAP:config})

    def test_rejects_network_opcode_as_internal_rpfs_event(self):
        config=mapping(True); config["rpfs"]["event_id"]=0x24
        with self.assertRaises(ValueError): adapt_interview(interview(),{CAP:config})

if __name__=="__main__": unittest.main(verbosity=2)
