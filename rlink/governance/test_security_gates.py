import json,pathlib,unittest
class Tests(unittest.TestCase):
 def test_oscar_decision_has_only_bounded_outcomes(self):
  p=pathlib.Path(__file__).with_name("oscar-decision.schema.json")
  x=json.loads(p.read_text());self.assertEqual(x["properties"]["decision"]["enum"],["OK","DEFER","REFUSE"]);self.assertIn("signature",x["required"]);self.assertIn("nonce",x["required"])
 def test_fail_closed(self):
  x=json.loads(pathlib.Path(__file__).with_name("security-gates-v1.json").read_text())
  self.assertFalse(x["public_enrollment_enabled"]);self.assertFalse(x["privileged_radio_operations_enabled"])
  self.assertTrue(all(v is False for v in x["gates"].values()))
  required={"oscar_signature_verification","durable_oscar_nonce_replay","authenticated_peer_session_binding","supervisor_lease_enforcement","outbound_action_authorization","chirp_descriptor_signature_verification","gateway_adapter_lease_enforcement"}
  self.assertTrue(required.issubset(x["required_for_public_enrollment"]))
  self.assertTrue(required.issubset(x["required_for_privileged_radio_operations"]))
  self.assertTrue(required.issubset(x["gates"]))
  dashboard={"private_inventory_authentication","authenticated_sse","reverse_proxy_server_side_token_injection","public_aggregate_redaction"}
  self.assertTrue(dashboard.issubset(x["gates"]))
  self.assertTrue(dashboard.issubset(x["required_for_public_dashboard"]))
if __name__=="__main__":unittest.main()
