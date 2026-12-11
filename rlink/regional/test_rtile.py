import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from rtile import encode_parent_tile,decode_parent_tile,normalize_node_location,capacity_summary,public_record

class Tests(unittest.TestCase):
 def test_roundtrip(self):
  for p in [(0,0),(48,48),(3,41)]:
   self.assertEqual(decode_parent_tile(encode_parent_tile(*p)),p)

 def test_reserved_and_range(self):
  with self.assertRaises(ValueError):
   decode_parent_tile(b"\\x10\\x00")
  with self.assertRaises(ValueError):
   encode_parent_tile(49,0)

 def test_child(self):
  self.assertEqual(normalize_node_location({"region_id":"socal","profile_version":1,"x":1,"y":2,"child_index":99})["precision"],"100m")

 def test_public_record_redacts_child(self):
  x=public_record({"rtile":{"region_id":"r","tile_hex":"0001","child_index":42,"precision":"100m"}})
  self.assertNotIn("child_index",x["rtile"])
  self.assertEqual(x["rtile"]["precision"],"1km")

 def test_capacity_deduplicates_repeated_events(self):
  tile={"region_id":"r","tile_hex":"0001"}
  nodes=[{"gateway_id":"g","node_id":"n","rtile":tile}]
  events=[{"gateway_id":"g","node_id":"n","rtile":tile} for _ in range(5)]
  s=capacity_summary(nodes,events,local_core_region_id="r",local_core_tile_ids=["0001"])
  self.assertEqual(s["observed_nodes"],1)
  self.assertIsNone(s["local_core"]["area_sq_km"])

 def test_rtile_rejects_boolean_and_fractional_coordinates(self):
  with self.assertRaises(ValueError):
   encode_parent_tile(True, 2)
  with self.assertRaises(ValueError):
   encode_parent_tile(1.5, 2)
  with self.assertRaises(ValueError):
   normalize_node_location({"region_id":"venice","profile_version":True,"x":1,"y":2})
  with self.assertRaises(ValueError):
   normalize_node_location({"region_id":"venice","profile_version":1,"x":1.5,"y":2})
  with self.assertRaises(ValueError):
   normalize_node_location({"region_id":"venice","profile_version":1,"x":1,"y":2,"child_index":2.5})
  with self.assertRaises(ValueError):
   normalize_node_location({"region_id":"venice west","profile_version":1,"x":1,"y":2})

if __name__=="__main__":
 unittest.main()
