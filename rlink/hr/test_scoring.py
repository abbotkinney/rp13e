import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from scoring import score_interview
class Tests(unittest.TestCase):
 def test_weighted_score(self):
  x=score_interview({k:1 for k in ("correctness","reliability","mcp_compatibility","security","efficiency","honest_failure")})
  self.assertEqual(x["score"],100);self.assertFalse(x["authority_granted"])
 def test_bounds(self):
  with self.assertRaises(ValueError):score_interview({"security":2})
if __name__=="__main__":unittest.main()
