import json, os, threading, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
import native_host_gateway as nhg
from native_host_gateway import NativeHandler, DriverError, MeshCoreCompanionDriver, SendJournal

class FakeDriver:
 def __init__(self):self.sent=[]
 def snapshot(self):return {"nodes":[{"node_id":"n1"}],"channels":[{"channel_id":"c1"}]}
 def send(self,destination,channel,payload,message_id):self.sent.append((destination,channel,payload,message_id));return {"status":"custody","message_id":message_id}
class NativeHostTests(unittest.TestCase):
 def setUp(self):
  self.driver=FakeDriver();self.server=ThreadingHTTPServer(("127.0.0.1",0),NativeHandler);self.server.driver=self.driver;self.server.token="x"*32;self.server.transport="meshtastic";self.server.max_payload=180;self.server.journal=SendJournal(":memory:")
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.base="http://127.0.0.1:%d"%self.server.server_address[1]
 def tearDown(self):self.server.shutdown();self.server.server_close()
 def req(self,path,method="GET",body=None,token="x"*32):
  data=json.dumps(body).encode() if body is not None else None
  req=urllib.request.Request(self.base+path,data=data,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},method=method)
  with urllib.request.urlopen(req,timeout=2) as r:return r.status,json.loads(r.read() or b"{}")
 def test_auth_and_snapshot(self):
  with self.assertRaises(urllib.error.HTTPError) as e:self.req("/api/v1/state",token="bad")
  self.assertEqual(e.exception.code,401)
  _,state=self.req("/api/v1/state");self.assertEqual(state["nodes"][0]["node_id"],"n1")
 def test_native_send_is_closed_by_default_even_with_adapter_token(self):
  self.assertFalse(nhg.PRIVILEGED_RADIO_OPERATIONS_ENABLED)
  with self.assertRaises(urllib.error.HTTPError) as e:
   self.req("/api/v1/send","POST",{"message_id":"m1","destination_id":"node","channel_id":"c1","payload":"hi","expires_at":9999999999})
  self.assertEqual(e.exception.code,403)
  self.assertEqual(self.driver.sent,[])
 def test_native_send_idempotency_when_release_gate_is_explicitly_enabled_in_test(self):
  previous=nhg.PRIVILEGED_RADIO_OPERATIONS_ENABLED
  nhg.PRIVILEGED_RADIO_OPERATIONS_ENABLED=True
  try:
   _,result=self.req("/api/v1/send","POST",{"message_id":"m1","destination_id":"node","channel_id":"c1","payload":"hi","expires_at":9999999999})
   self.assertEqual(result["status"],"custody");self.assertEqual(self.driver.sent[0][3],"m1")
   body={"message_id":"once","destination_id":"node","channel_id":"c1","payload":"hi","expires_at":9999999999}
   self.req("/api/v1/send","POST",body)
   _,replay=self.req("/api/v1/send","POST",body)
   self.assertTrue(replay["idempotent_replay"])
   self.assertEqual(len(self.driver.sent),2)
  finally:nhg.PRIVILEGED_RADIO_OPERATIONS_ENABLED=previous
 def test_meshcore_contract_is_channel_only(self):
  driver=MeshCoreCompanionDriver("http://localhost","secret")
  with self.assertRaises(PermissionError):driver.send("peer-1","c1","hello","m1")
if __name__=="__main__":unittest.main()
