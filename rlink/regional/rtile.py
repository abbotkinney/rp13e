"""R13 Tile (RTile) metadata and observation-only capacity summaries."""
from collections import Counter
PARENT_CELLS=49
def encode_parent_tile(x,y):
 if not (0<=int(x)<PARENT_CELLS and 0<=int(y)<PARENT_CELLS):raise ValueError("tile x/y must be 0..48")
 return ((int(x)<<6)|int(y)).to_bytes(2,"big")
def decode_parent_tile(raw):
 if not isinstance(raw,(bytes,bytearray)) or len(raw)!=2:raise ValueError("tile must be 2 bytes")
 v=int.from_bytes(raw,"big")
 if v>>12:raise ValueError("reserved bits must be zero")
 x,y=(v>>6)&63,v&63
 if x>=49 or y>=49:raise ValueError("tile outside active 49x49 grid")
 return x,y
def normalize_node_location(tile):
 if not isinstance(tile,dict):raise ValueError("rtile must be object")
 if int(tile.get("profile_version",0))!=1:raise ValueError("unsupported grid profile")
 region=str(tile.get("region_id",""))
 if not region or len(region)>48:raise ValueError("region_id required")
 x,y=int(tile["x"]),int(tile["y"]);packed=encode_parent_tile(x,y)
 child=tile.get("child_index")
 if child is not None and not 0<=int(child)<100:raise ValueError("child index must be 0..99")
 return {"region_id":region,"profile_version":1,"tile_hex":packed.hex(),"x":x,"y":y,"child_index":None if child is None else int(child),"precision":"100m" if child is not None else "1km"}
def capacity_summary(nodes,events=(),*,local_core_region_id=None,local_core_tile_ids=None,target_min=300,target_max=500):
 # Merge node inventory and event sightings by gateway+node so traffic frequency never inflates node count.
 unique={}
 for n in list(nodes)+list(events):
  loc=n.get("rtile")
  if not isinstance(loc,dict) or not loc.get("region_id") or not loc.get("tile_hex"):continue
  ident=(str(n.get("gateway_id","")),str(n.get("node_id","")))
  if ident[1] and ident in unique:
   # retain the latest supplied tile record, but do not count repeated messages.
   unique[ident]=loc
  else:
   unique[ident if ident[1] else ("anonymous",str(len(unique)))]=loc
 counts=Counter((v["region_id"],v["tile_hex"]) for v in unique.values())
 tiles=set(local_core_tile_ids or [])
 local=sum(v for (r,t),v in counts.items() if local_core_region_id==r and t in tiles)
 return {"schema":"rlink-regional-capacity/1","observed_nodes":sum(counts.values()),"distinct_observed_tiles":len(counts),"local_core":{"region_id":local_core_region_id,"measured_tile_count":len(tiles),"observed_nodes":local,"hypothesis_min":target_min,"hypothesis_max":target_max,"target_is_met":local>=target_min if tiles else None,"area_sq_km":None,"density_per_sq_km":None,"note":"Area and density require an operator-measured local-core boundary."},"tiles":[{"region_id":r,"tile_hex":t,"observed_nodes":v} for (r,t),v in sorted(counts.items())],"trust_note":"Observed counts are not enrolled, qualified, authorized, available, or unique physical people."}

def public_location(location):
 """Return only parent-cell metadata; never expose 100m child precision."""
 if not isinstance(location,dict):return None
 return {"region_id":location.get("region_id"),"profile_version":location.get("profile_version",1),"tile_hex":location.get("tile_hex"),"precision":"1km"}
def public_record(record):
 out=dict(record)
 if isinstance(out.get("rtile"),dict):out["rtile"]=public_location(out["rtile"])
 out.pop("tile_x",None);out.pop("tile_y",None);out.pop("child_index",None)
 out.pop("supervisor_worker_id",None);out.pop("supervisor_scopes",None);out.pop("supervisor_lease_expires_at",None)
 return out
