import unittest
from adapter_contract import validate_manifest, normalized_event, ContractError

class AdapterContractTests(unittest.TestCase):
 def base(self):
  return {"adapter_id":"msh-1","gateway_id":"gw-1","name":"Meshtastic host","version":"0.3","transport":"meshtastic","native_stack":"meshtastic-python","capabilities":["receive","send","unicast","delivery_receipts"],"max_payload_bytes":180,"mac_owned_by_gateway":True,"native_reliability_owned_by_gateway":True}
 def test_valid_manifest_is_hashed(self):
  m=validate_manifest(self.base());self.assertEqual(len(m["manifest_sha256"]),64);self.assertEqual(m["contract_version"],"0.3")
 def test_rejects_second_mac_owner(self):
  m=self.base();m["mac_owned_by_gateway"]=False
  with self.assertRaises(ContractError):validate_manifest(m)
 def test_ham_requires_explicit_plaintext_and_operator_gate(self):
  m=self.base();m.update({"transport":"ham-kiss","encrypted_payloads":False,"automatic_cross_transport_forwarding":False,"operator_tx_gate":True})
  self.assertEqual(validate_manifest(m)["transport"],"ham-kiss")
  m["automatic_cross_transport_forwarding"]=True
  with self.assertRaises(ContractError):validate_manifest(m)
 def test_meshcore_native_contact_unicast_is_a_valid_capability(self):
  m=self.base();m.update({"transport":"meshcore","native_stack":"meshcore_py"})
  self.assertIn("unicast",validate_manifest(m)["capabilities"])
 def test_normalized_event_attaches_gateway_identity(self):
  m=validate_manifest(self.base());e=normalized_event({"event_id":"e1","node_id":"n1","channel_id":"c1","direction":"rx","observed_at":"2026-12-10T10:00:00Z","payload_bytes":4,"delivery_state":"observed"},m)
  self.assertEqual(e["gateway_id"],"gw-1");self.assertEqual(e["transport"],"meshtastic")
 def test_rejects_oversize_payload(self):
  m=validate_manifest(self.base())
  with self.assertRaises(ContractError):normalized_event({"event_id":"e","node_id":"n","channel_id":"c","direction":"rx","observed_at":"now","payload_bytes":181,"delivery_state":"observed"},m)
if __name__=="__main__":unittest.main()
