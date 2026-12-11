import hashlib,json,os,tempfile,threading,time,unittest,urllib.request,urllib.error
from http.server import ThreadingHTTPServer
import collector_v03 as v03
from adapter_contract import validate_manifest
import collector
class V03Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();os.environ["RLINK_DB_PATH"]=str(cls.tmp.name+"/v03.sqlite");collector.DB=os.environ["RLINK_DB_PATH"]
  os.environ["RLINK_GATEWAY_TOKEN_SHA256"]=json.dumps({"gw-a":hashlib.sha256(b"ga").hexdigest(),"gw-b":hashlib.sha256(b"gb").hexdigest(),"gw-relay":hashlib.sha256(b"gr").hexdigest(),"ham-a":hashlib.sha256(b"ha").hexdigest(),"ham-b":hashlib.sha256(b"hb").hexdigest()})
  os.environ["RLINK_ROOM_TOKEN_SHA256"]=hashlib.sha256(b"room").hexdigest()
  cls.server=ThreadingHTTPServer(("127.0.0.1",0),collector.Handler);threading.Thread(target=cls.server.serve_forever,daemon=True).start();cls.base="http://127.0.0.1:%d"%cls.server.server_address[1]
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.tmp.cleanup()
 def setUp(self):
  self._old_gate=v03.PRIVILEGED_RADIO_OPERATIONS_ENABLED
  v03.PRIVILEGED_RADIO_OPERATIONS_ENABLED=True
 def tearDown(self):
  v03.PRIVILEGED_RADIO_OPERATIONS_ENABLED=self._old_gate
 def req(self,path,method="GET",body=None,token="room"):
  data=json.dumps(body).encode() if body is not None else None;h={"Authorization":"Bearer "+token}
  if data is not None:h["Content-Type"]="application/json"
  q=urllib.request.Request(self.base+path,data=data,headers=h,method=method)
  with urllib.request.urlopen(q,timeout=3) as r:return r.status,json.loads(r.read() or b"{}")
 def manifest(self,aid,gid):
  return {"adapter_id":aid,"gateway_id":gid,"name":aid,"version":"0.3.0","transport":"meshtastic","native_stack":"meshtastic-python","capabilities":["receive","send","unicast","broadcast","delivery_receipts","node_inventory"],"max_payload_bytes":180,"mac_owned_by_gateway":True,"native_reliability_owned_by_gateway":True}
 def test_register_list_revoke_and_enforce_on_ingest(self):
  m=self.manifest("meshtastic-venice-a","gw-a")
  status,out=self.req("/api/v1/adapters/register","POST",{"manifest":m});self.assertEqual(status,201);self.assertTrue(out["registered"])
  _,listed=self.req("/api/v1/adapters");self.assertEqual(listed["items"][0]["manifest"]["adapter_id"],m["adapter_id"])
  with self.assertRaises(urllib.error.HTTPError) as e:self.req("/api/v1/adapters/register","POST",{"manifest":m},"bad")
  self.assertEqual(e.exception.code,401)
  self.req("/api/v1/gateways/gw-a/events","POST",{"gateway":{"gateway_id":"gw-a","adapter_id":m["adapter_id"],"transport":"meshtastic","send_enabled":True,"adapter_manifest_sha256":validate_manifest(m)["manifest_sha256"]},"nodes":[],"channels":[],"events":[]},"ga")
  self.req("/api/v1/adapters/"+m["adapter_id"]+"/revoke","POST",{},"room")
  with self.assertRaises(urllib.error.HTTPError) as e:self.req("/api/v1/gateways/gw-a/events","POST",{"gateway":{"gateway_id":"gw-a","adapter_id":m["adapter_id"],"transport":"meshtastic"},"nodes":[],"channels":[],"events":[]},"ga")
  self.assertEqual(e.exception.code,403)
 def test_cross_gateway_selects_authorized_destination_gateway(self):
  for gid,token,node in [("gw-a","ga","source-node"),("gw-b","gb","target-node")]:
   body={"gateway":{"gateway_id":gid,"transport":"meshtastic","authorized":True,"send_enabled":True},"nodes":[{"node_id":node,"send_enabled":True}],"channels":[{"channel_id":"primary","send_enabled":True}],"events":[]}
   self.req("/api/v1/gateways/"+gid+"/events","POST",body,token)
  _,queued=self.req("/api/v1/messages","POST",{"gateway_id":"gw-a","destination_id":"target-node","channel_id":"primary","payload":"cross-gateway hello","client_nonce":"cross-1"})
  self.assertEqual(queued["state"],"queued")
  _,out=self.req("/api/v1/gateways/gw-b/outbox",token="gb")
  self.assertEqual(out["messages"][0]["destination_id"],"target-node")
  _,decisions=self.req("/api/v1/routes/decisions")
  self.assertEqual(decisions["items"][0]["selected_gateway"],"gw-b")
 def test_learned_next_hop_routes_through_gateway_without_local_node(self):
  source={"gateway":{"gateway_id":"gw-a","transport":"meshtastic","authorized":True,"send_enabled":True},"nodes":[{"node_id":"source","send_enabled":True}],"channels":[{"channel_id":"primary","send_enabled":True}],"events":[]}
  relay={"gateway":{"gateway_id":"gw-relay","transport":"meshtastic","authorized":True,"send_enabled":True,"route_forwarding_enabled":True},"nodes":[],"channels":[{"channel_id":"primary","send_enabled":True}],"events":[]}
  self.req("/api/v1/gateways/gw-a/events","POST",source,"ga")
  self.req("/api/v1/gateways/gw-relay/events","POST",relay,"gr")
  db=collector.db()
  db.execute("INSERT INTO routes(destination_id,next_hop_id,transport,successes,failures,last_observed,latency_ms,hops) VALUES(?,?,?,?,?,?,?,?)",("far-node","gw-relay","meshtastic",8,1,time.time(),180,2))
  db.commit()
  _,queued=self.req("/api/v1/messages","POST",{"gateway_id":"gw-a","destination_id":"far-node","channel_id":"primary","payload":"forward me","client_nonce":"learned-1"})
  self.assertEqual(queued["selected_gateway"],"gw-relay")
  _,out=self.req("/api/v1/gateways/gw-relay/outbox",token="gr")
  self.assertEqual(out["messages"][0]["destination_id"],"far-node")
 def test_kiss_is_not_cross_gateway_routed(self):
  for gid,token,node in [("ham-a","ha","ham-src"),("ham-b","hb","ham-dest")]:
   body={"gateway":{"gateway_id":gid,"transport":"ham-kiss","authorized":True,"send_enabled":True,"operator_tx_gate":True,"encrypted_payloads":False,"automatic_cross_transport_forwarding":False},"nodes":[{"node_id":node,"send_enabled":True}],"channels":[{"channel_id":"ham-kiss-ui","send_enabled":True}],"events":[]}
   self.req("/api/v1/gateways/"+gid+"/events","POST",body,token)
  with self.assertRaises(urllib.error.HTTPError) as e:
   self.req("/api/v1/messages","POST",{"gateway_id":"ham-a","destination_id":"ham-dest","channel_id":"ham-kiss-ui","payload":"plain test","client_nonce":"ham-cross"})
  self.assertEqual(e.exception.code,404)
 def test_outbound_submission_is_closed_by_default(self):
  v03.PRIVILEGED_RADIO_OPERATIONS_ENABLED=False
  with self.assertRaises(urllib.error.HTTPError) as e:
   self.req("/api/v1/messages","POST",{"gateway_id":"gw-a","destination_id":"node","channel_id":"primary","payload":"blocked","client_nonce":"closed-gate"})
  self.assertEqual(e.exception.code,403)
 def test_traffic_intelligence_is_observation_only(self):
  _,data=self.req("/api/v1/traffic/intelligence")
  self.assertIn("policy_note",data);self.assertIn("route_candidates",data)
if __name__=="__main__":unittest.main()
