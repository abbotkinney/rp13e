import json,pathlib,unittest
class Tests(unittest.TestCase):
 def test_fail_closed(self):
  x=json.loads(pathlib.Path(__file__).with_name("security-gates-v1.json").read_text())
  self.assertFalse(x["public_enrollment_enabled"]);self.assertFalse(x["privileged_radio_operations_enabled"])
  self.assertTrue(all(v is False for v in x["gates"].values()))
if __name__=="__main__":unittest.main()
