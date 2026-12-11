import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from interview import interview
class Fake:
 def list_tools(self):return [{"name":x} for x in ("list_nodes","query_metrics","send_message","run_shell")]
 def call_tool(self,n,a):return {"ok":True}
class Tests(unittest.TestCase):
 def test_approval_required(self):
  class NoCall:
   def list_tools(self):return [{"name":"list_nodes"}]
   def call_tool(self,*a):raise AssertionError()
  self.assertEqual(interview(NoCall(),machine_id="m",build_id="b",approved=False)["status"],"blocked")
 def test_only_read_allowlist(self):
  r=interview(Fake(),machine_id="m",build_id="b",approved=True)
  self.assertEqual(r["summary"]["invoked"],2);self.assertFalse(r["authority_granted"]);self.assertFalse(r["lease_issued"])
if __name__=="__main__":unittest.main()
