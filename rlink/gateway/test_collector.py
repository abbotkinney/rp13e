import hashlib, json, os, tempfile, threading, unittest, urllib.request, urllib.error, time
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from pathlib import Path
import collector

class CollectorApiTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory()
  os.environ.pop("PHONECIAN_SUPERVISOR_URL",None);os.environ.pop("PHONECIAN_SUPERVISOR_ADMIN_TOKEN",None)
  os.environ["RLINK_DB_PATH"]=str(Path(cls.tmp.name)/"test.sqlite3")
  collector.DB=os.environ["RLINK_DB_PATH"]
  os.environ["RLINK_GATEWAY_TOKEN_SHA256"]=json.dumps({"gw-a":hashlib.sha256(b"gateway-secret").hexdigest(),"gw-mc":hashlib.sha256(b"meshcore-secret").hexdigest()})
  os.environ["RLINK_ROOM_TOKEN_SHA256"]=hashlib.sha256(b"room-secret").hexdigest()
  cls.server=ThreadingHTTPServer(("127.0.0.1",0),collector.Handler)
  cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
  cls.base="http://127.0.0.1:%d"%cls.server.server_address[1]
 @classmethod
 def tearDownClass(cls):
  cls.server.shutdown();cls.server.server_close();cls.tmp.cleanup()
 def request(self,path,method="GET",body=None,token=None):
  data=None if body is None else json.dumps(body).encode()
  headers={}
  if data is not None:headers["Content-Type"]="application/json"
  if token:headers["Authorization"]="Bearer "+token
  req=urllib.request.Request(self.base+path,data=data,headers=headers,method=method)
  with urllib.request.urlopen(req,timeout=3) as r:return r.status,json.loads(r.read() or b"{}")
 def test_sse_resume_cursor_uses_standard_last_event_id(self):
  self.assertEqual(collector.sse_resume_cursor("/api/v1/events?after=3","17"),17)
  self.assertEqual(collector.sse_resume_cursor("/api/v1/events?after=3",None),3)
  self.assertEqual(collector.sse_resume_cursor("/api/v1/events?after=3","not-an-id"),3)
  self.assertEqual(collector.sse_resume_cursor("/api/v1/events?after=-4",None),0)
  self.assertEqual(collector.sse_resume_cursor("/api/v1/events?after=9",str(2**63)),0)
 def test_gateway_ingest_snapshot_outbox_and_route_receipt(self):
  payload={"gateway":{"gateway_id":"gw-a","label":"Venice relay","transport":"meshtastic","overlay":"wireguard","locality":"Venice","authorized":True,"send_enabled":True},"nodes":[{"node_id":"1234abcd","label":"Node A","send_enabled":True,"receive_enabled":True,"enrolled":True,"authorized":True,"tile_x":1,"tile_y":2,"region_id":"socal-west","grid_profile_version":1,"child_index":42}],"channels":[{"channel_id":"primary","channel_label":"Primary","preset":"LONG_FAST","send_enabled":True}],"events":[{"event_id":"ev-1","transport":"meshtastic","node_id":"1234abcd","channel_id":"primary","channel_label":"Primary","preset":"LONG_FAST","direction":"rx","observed_at":"2026-12-10T08:00:00Z","payload_bytes":18,"delivery_state":"observed","privacy_class":"private","payload_preview":"must be redacted"}],"observations":[{"transport":"meshtastic","channel_id":"primary","channel_label":"Primary","preset":"LONG_FAST","observed_at":"2026-12-10T08:00:00Z","rssi_dbm":-93,"snr_db":4.5,"airtime_us":32000,"source":"gateway-radio-metrics","confidence_permille":900}]}
  status,out=self.request("/api/v1/gateways/gw-a/events","POST",payload,"gateway-secret");self.assertEqual(status,202);self.assertEqual(out["accepted"],1)
  status,snap=self.request("/api/v1/snapshot",token="room-secret");self.assertEqual(status,200);self.assertEqual(snap["traffic_1m"]["messages"],1);self.assertIsNone(snap["recent_events"][0]["payload_preview"]);self.assertEqual(snap["spectrum_observations"][0]["rssi_dbm"],-93);self.assertFalse(snap["nodes"][0]["enrolled"]);self.assertFalse(snap["nodes"][0]["authorized"]);self.assertEqual(snap["nodes"][0]["discovery_state"],"observed");self.assertEqual(snap["regional_capacity"]["observed_nodes"],1);self.assertEqual(snap["nodes"][0]["rtile"]["precision"],"1km");self.assertNotIn("child_index",snap["nodes"][0]["rtile"]);self.assertEqual(snap["supervisor_authorization"]["status"],"not_configured");self.assertFalse(snap["gateways"][0]["send_enabled"]);self.assertTrue(snap["gateways"][0]["reported_send_enabled"]);self.assertFalse(snap["channels"][0]["send_enabled"]);self.assertTrue(snap["nodes"][0]["reported_send_enabled"]);self.assertFalse(snap["nodes"][0]["send_enabled"])
  with self.assertRaises(urllib.error.HTTPError) as err:self.request("/api/v1/messages","POST",{"gateway_id":"gw-a","destination_id":"1234abcd","channel_id":"primary","payload":"hello mesh","client_nonce":"nonce-1","expires_at_epoch":time.time()+120},"room-secret")
  self.assertEqual(err.exception.code,403)
  c=collector.db();c.execute("INSERT INTO outbox VALUES(?,?,?,?,?,?,?,?,?,NULL)",("stale-message",None,"gw-a","1234abcd","primary","old queued payload","queued",time.time(),time.time()+120));c.commit();c.close()
  with self.assertRaises(urllib.error.HTTPError) as err:self.request("/api/v1/gateways/gw-a/outbox",token="gateway-secret")
  self.assertEqual(err.exception.code,403)
  receipt={"message_id":"stale-message","status":"delivered","route_observation":{"destination_id":"1234abcd","next_hop_id":"gw-a","transport":"meshtastic","latency_ms":240,"hops":2,"rssi_dbm":-93,"snr_db":4.5}}
  self.request("/api/v1/gateways/gw-a/receipts","POST",receipt,"gateway-secret")
  _,snap=self.request("/api/v1/snapshot",token="room-secret");self.assertEqual(snap["routes"][0]["successes"],1)
 def test_public_snapshot_is_aggregate_only(self):
  status,snap=self.request("/api/v1/snapshot")
  self.assertEqual(status,200);self.assertEqual(snap["schema"],"rlink-public-summary/1")
  self.assertEqual(snap["privacy"],"aggregate-only")
  for key in ("nodes","gateways","channels","recent_events","routes","spectrum_observations","supervisor_authorization"):
   self.assertNotIn(key,snap)
  self.assertNotIn("gw-a",json.dumps(snap));self.assertNotIn("1234abcd",json.dumps(snap))
 def test_private_inventory_endpoints_require_room_token(self):
  for path in ("/api/v1/gateways","/api/v1/nodes","/api/v1/channels","/api/v1/events"):
   with self.assertRaises(urllib.error.HTTPError) as err:self.request(path)
   self.assertEqual(err.exception.code,401)
  for path in ("/api/v1/gateways","/api/v1/nodes","/api/v1/channels"):
   status,_=self.request(path,token="room-secret")
   self.assertEqual(status,200)
  status,snap=self.request("/api/v1/snapshot",token="room-secret")
  self.assertIn("nodes",snap);self.assertIn("recent_events",snap)
 def test_supervisor_read_view_requires_https_and_dedicated_token(self):
  with patch.dict(os.environ,{"PHONECIAN_SUPERVISOR_URL":"http://example.com","PHONECIAN_SUPERVISOR_RLINK_READ_TOKEN":"x"*40}):
   self.assertEqual(collector.supervisor_authorizations()["status"],"unavailable")
  with patch.dict(os.environ,{},clear=False):
   os.environ.pop("PHONECIAN_SUPERVISOR_URL",None);os.environ.pop("PHONECIAN_SUPERVISOR_RLINK_READ_TOKEN",None)
   self.assertEqual(collector.supervisor_authorizations()["status"],"not_configured")
 def test_supervisor_lease_is_display_only_not_radio_authority(self):
  nodes=[{"node_id":"node-1","authorized":False}]
  view={"status":"connected","nodes":[{"telemetry_node_id":"node-1","worker_id":"worker-a","active_leases":[{"scope":"telemetry:read","expires_at":"2030-01-01T00:00:00Z"}]}]}
  collector.attach_supervisor_leases(nodes,view)
  self.assertTrue(nodes[0]["supervisor_lease_active"]);self.assertFalse(nodes[0]["authorized"])
  public=collector.public_record(nodes[0]);self.assertNotIn("supervisor_worker_id",public);self.assertNotIn("supervisor_scopes",public)
 def test_meshcore_channel_and_unicast_transmit_both_remain_closed(self):
  payload={"gateway":{"gateway_id":"gw-mc","label":"MeshCore Venice","transport":"meshcore","overlay":"wireguard","locality":"Venice","authorized":True,"send_enabled":True},"nodes":[{"node_id":"peer-1","label":"MeshCore peer","send_enabled":False,"receive_enabled":True}],"channels":[{"channel_id":"meshcore-community","channel_label":"Community","preset":"MESHCORE_CHANNEL","send_enabled":True}],"events":[]}
  self.request("/api/v1/gateways/gw-mc/events","POST",payload,"meshcore-secret")
  for destination,nonce in (("@channel","mc-group"),("peer-1","mc-peer")):
   with self.assertRaises(urllib.error.HTTPError) as err:self.request("/api/v1/messages","POST",{"gateway_id":"gw-mc","destination_id":destination,"channel_id":"meshcore-community","payload":"blocked test","client_nonce":nonce},"room-secret")
   self.assertEqual(err.exception.code,403)
 def test_privileged_radio_gate_is_not_environment_overrideable(self):
  with patch.dict(os.environ,{"RLINK_PRIVILEGED_RADIO_OPERATIONS_ENABLED":"true"}):
   self.assertFalse(collector.PRIVILEGED_RADIO_OPERATIONS_ENABLED)
 def test_gateway_authentication_is_required(self):
  with self.assertRaises(urllib.error.HTTPError) as err:self.request("/api/v1/gateways/gw-a/events","POST",{"events": []})
  self.assertEqual(err.exception.code,401)
 def test_event_redaction_and_validation(self):
  e=collector.clean_event({"event_id":"x","transport":"meshcore","node_id":"n","channel_id":"c","preset":"p","direction":"rx","observed_at":"now","payload_bytes":3,"delivery_state":"observed","privacy_class":"private","payload_preview":"secret"},"gw")
  self.assertIsNone(e["payload_preview"])
  with self.assertRaises(ValueError):collector.clean_event({"event_id":"bad"},"gw")
if __name__=="__main__":unittest.main()
