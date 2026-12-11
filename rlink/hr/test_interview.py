import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from interview import interview
from prototype.semantic_policy_adapter import adapt_interview
class Fake:
 def __init__(self):self.calls=[]
 def list_tools(self):return [{"name":"list_nodes","inputSchema":{"type":"object","properties":{},"required":[]}},{"name":"query_metrics","inputSchema":{"type":"object","properties":{"metric":{"type":"string"}},"required":["metric"]}},{"name":"send_message","inputSchema":{"type":"object","properties":{},"required":[]}}]
 def call_tool(self,n,a):self.calls.append((n,a));return {"node_id":"node-a"} if n=="list_nodes" else {"cpu":0.2}
class Tests(unittest.TestCase):
 def test_approval_required(self):
  class NoCall:
   def list_tools(self):return [{"name":"list_nodes"}]
   def call_tool(self,*a):raise AssertionError()
  self.assertEqual(interview(NoCall(),machine_id="m",build_id="b",approved=False)["status"],"blocked")
 def test_ported_policy_adapter_is_importable_and_dry_run(self):
  report=interview(Fake(),machine_id="m",build_id="b",approved=True)
  self.assertGreater(report["registry"]["triple_count"],0)
  out=adapt_interview(report)
  self.assertEqual(out["mode"],"dry-run")
  self.assertFalse(any(x.get("authority_granted",False) for x in out["results"]))
 def test_only_read_allowlist_and_schema_args(self):
  f=Fake();r=interview(f,machine_id="m",build_id="b",approved=True)
  self.assertEqual(r["summary"]["invoked"],2);self.assertFalse(r["authority_granted"]);self.assertFalse(r["lease_issued"])
  self.assertEqual(next(a for n,a in f.calls if n=="query_metrics"),{"metric":"system.cpu"})
  self.assertFalse(any(n=="send_message" for n,a in f.calls))
    def test_receiver_self_report_is_never_marked_verified(self):
        from interview import verify_receiver
        report={"schema":"rlink-hr-interview/1","status":"completed"}
        out=verify_receiver(report,{"receiver_process":"separate-python-process","round_trip_exact":True,"observations":3})
        self.assertEqual(out["receiver_evidence"]["status"],"reported")
        self.assertIn("not independent verification",out["receiver_evidence"]["verification_note"])

if __name__=="__main__":unittest.main()
