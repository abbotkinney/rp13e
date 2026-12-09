import json, threading, unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from rp13e_dashboard import DashboardState, make_handler

class DashboardTests(unittest.TestCase):
 def setUp(self):
  self.state=DashboardState(); self.server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(self.state))
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
  self.conn=HTTPConnection("127.0.0.1",self.server.server_port)
 def tearDown(self):
  self.conn.close(); self.server.shutdown(); self.server.server_close()
 def test_health(self):
  self.conn.request("GET","/api/health"); r=self.conn.getresponse()
  self.assertEqual(r.status,200); self.assertTrue(json.loads(r.read())["ok"])
 def test_status(self):
  self.state.add_event("info","sample"); self.conn.request("GET","/api/status"); r=self.conn.getresponse(); d=json.loads(r.read())
  self.assertEqual(r.status,200); self.assertEqual(d["mode"],"read-only"); self.assertEqual(d["events"][0]["detail"],"sample")
 def test_dashboard(self):
  self.conn.request("GET","/"); r=self.conn.getresponse(); body=r.read().decode()
  self.assertEqual(r.status,200); self.assertIn("RP-13E Index",body); self.assertIn("READ-ONLY DEVELOPMENT DASHBOARD",body)
 def test_post_disabled(self):
  self.conn.request("POST","/api/send",body=b"{}"); r=self.conn.getresponse(); d=json.loads(r.read())
  self.assertEqual(r.status,405); self.assertEqual(d["error"],"read_only")
if __name__=="__main__": unittest.main(verbosity=2)
