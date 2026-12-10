import base64,json,os,tempfile,threading,unittest,urllib.request,urllib.error
from http.server import ThreadingHTTPServer
from unittest.mock import patch

class EnrollmentTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory(); cls.env=patch.dict(os.environ,{"LWEB_ENROLLMENT_DB":os.path.join(cls.tmp.name,"db.sqlite3"),"LWEB_ADMIN_TOKEN":"a"*48,"LWEB_ENROLLMENT_ENABLED":"true"}); cls.env.start()
  import lweb_enrollment as m
  cls.m=m; cls.server=ThreadingHTTPServer(("127.0.0.1",0),m.Handler)
  cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()
  cls.base="http://127.0.0.1:%d"%cls.server.server_port
 @classmethod
 def tearDownClass(cls):
  cls.server.shutdown(); cls.server.server_close(); cls.env.stop(); cls.tmp.cleanup()
 def req(self,path,obj=None,auth=None):
  raw=None if obj is None else json.dumps(obj).encode()
  req=urllib.request.Request(self.base+path,data=raw,headers={"Content-Type":"application/json",**({"Authorization":auth} if auth else {})})
  try:
   with urllib.request.urlopen(req) as r:return r.status,json.loads(r.read())
  except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
 def test_enrollment_closed_by_default_gate(self):
  old=self.m.ENROLLMENT_ENABLED
  self.m.ENROLLMENT_ENABLED=False
  try:
   self.assertEqual(self.req("/api/invitations",{},"Bearer "+"a"*48)[0],503)
   self.assertEqual(self.req("/api/enroll",{})[0],503)
  finally: self.m.ENROLLMENT_ENABLED=old
 def test_health(self):
  s,b=self.req("/health"); self.assertEqual(s,200); self.assertTrue(b["ok"])
 def test_admin_and_single_use_invite(self):
  self.assertEqual(self.req("/api/invitations",{})[0],401)
  s,i=self.req("/api/invitations",{"ttl_seconds":3600},"Bearer "+"a"*48); self.assertEqual(s,201)
  key=base64.b64encode(bytes(range(32))).decode()
  s,r=self.req("/api/enroll",{"invite_token":i["invite_token"],"machine_name":"node-alpha","ed25519_public_key":key,"node_id":1001})
  self.assertEqual(s,201); self.assertTrue(r["enrolled"])
  s,b=self.req("/api/enroll",{"invite_token":i["invite_token"],"machine_name":"node-beta","ed25519_public_key":base64.b64encode(bytes(range(1,33))).decode(),"node_id":1002})
  self.assertEqual(s,401)
 def test_invalid_key(self):
  _,i=self.req("/api/invitations",{},"Bearer "+"a"*48)
  s,_=self.req("/api/enroll",{"invite_token":i["invite_token"],"machine_name":"bad","ed25519_public_key":base64.b64encode(b"short").decode()})
  self.assertEqual(s,400)
 def test_aggregate_status_only(self):
  s,b=self.req("/api/status"); self.assertEqual(s,200); self.assertGreaterEqual(b["active_machines"],1); self.assertGreaterEqual(b["revoked_machines"],1); self.assertNotIn("node-alpha",json.dumps(b))

 def test_expired_invitation_rejected(self):
  _,inv=self.req("/api/invitations",{},"Bearer "+"a"*48)
  with self.m.connect() as db:
   db.execute("UPDATE invitations SET expires_at=0 WHERE invite_id=?",(inv["invite_id"],))
  pub=base64.b64encode(bytes(range(2,34))).decode()
  s,b=self.req("/api/enroll",{"invite_token":inv["invite_token"],"machine_name":"expired-node","ed25519_public_key":pub,"node_id":10000+seed})
  self.assertEqual(s,401)
 def test_invitation_secret_is_not_stored(self):
  _,inv=self.req("/api/invitations",{},"Bearer "+"a"*48)
  with self.m.connect() as db:
   row=db.execute("SELECT token_hash FROM invitations WHERE invite_id=?",(inv["invite_id"],)).fetchone()
  self.assertEqual(len(row[0]),64)
  self.assertNotEqual(row[0],inv["invite_token"])

 def _enrolled_machine(self,seed):
  _,inv=self.req("/api/invitations",{}, "Bearer "+"a"*48)
  pub=base64.b64encode(bytes((seed+i)%256 for i in range(32))).decode()
  status,result=self.req("/api/enroll",{"invite_token":inv["invite_token"],"machine_name":"revocation-test","ed25519_public_key":pub,"node_id":2002})
  self.assertEqual(status,201)
  return result["enrollment_id"]
 def test_revoke_requires_admin(self):
  enrollment_id=self._enrolled_machine(40)
  status,_=self.req("/api/machines/"+enrollment_id+"/revoke",{})
  self.assertEqual(status,401)
 def test_admin_revocation_is_audited_and_idempotent(self):
  enrollment_id=self._enrolled_machine(80)
  auth="Bearer "+"a"*48
  status,result=self.req("/api/machines/"+enrollment_id+"/revoke",{"reason":"lost_device"},auth)
  self.assertEqual(status,200); self.assertTrue(result["changed"]); self.assertEqual(result["status"],"revoked")
  status,again=self.req("/api/machines/"+enrollment_id+"/revoke",{},auth)
  self.assertEqual(status,200); self.assertFalse(again["changed"])
  with self.m.connect() as db:
   machine=db.execute("SELECT status FROM machines WHERE enrollment_id=?",(enrollment_id,)).fetchone()
   events=db.execute("SELECT action,reason FROM revocation_events WHERE enrollment_id=?",(enrollment_id,)).fetchall()
  self.assertEqual(machine[0],"revoked"); self.assertEqual(events,[("revoked","lost_device")])
 def test_revoke_unknown_machine(self):
  status,_=self.req("/api/machines/not-a-real-id/revoke",{},"Bearer "+"a"*48)
  self.assertEqual(status,404)

if __name__=="__main__": unittest.main()
