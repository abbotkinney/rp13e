import asyncio, unittest
from native_host_gateway import MeshCorePyDriver

class FakeEventType:
    ERROR="error";CHANNEL_MSG_RECV="channel";CONTACT_MSG_RECV="contact";ACK="ack"
class Event:
    def __init__(self,kind,payload=None):self.type=kind;self.payload=payload or {}
class FakeCommands:
    async def get_contacts(self):
        return Event("contacts",{"key1":{"public_key":"a"*64,"adv_name":"Venice node"}})
    async def get_channel(self,idx):
        return Event("channel_info",{"name":"Venice chat"}) if idx==0 else Event("error")
    async def send_chan_msg(self,idx,text):return Event("msg_ok",{"channel_idx":idx})
    async def send_msg(self,dst,text):return Event("msg_sent",{"expected_ack":b"\x01\x02"})
class FakeMeshCore:
    def __init__(self):self.commands=FakeCommands();self.subscriptions={};self.started=False
    def subscribe(self,kind,callback):self.subscriptions[kind]=callback;return kind
    async def start_auto_message_fetching(self):self.started=True
    async def wait_for_event(self,kind,attribute_filters=None,timeout=None):return Event("ack",{"code":"0102"})
    def get_contact_by_key_prefix(self,prefix):return {"public_key":"a"*64}
    async def disconnect(self):pass

class MeshCoreDriverTests(unittest.TestCase):
 def setUp(self):
  self.client=FakeMeshCore();self.driver=MeshCorePyDriver(client=self.client,event_type=FakeEventType);self.driver.snapshot()
 def tearDown(self):self.driver.close()
 def test_native_contact_channel_inventory(self):
  state=self.driver.snapshot()
  self.assertEqual(state["nodes"][0]["node_id"],"a"*64)
  self.assertIn("meshcore-0",[c["channel_id"] for c in state["channels"]])
  self.assertIn("meshcore-dm",[c["channel_id"] for c in state["channels"]])
  self.assertTrue(self.client.started)
 def test_native_channel_and_direct_send(self):
  channel=self.driver.send("@channel","meshcore-0","hello","m1")
  direct=self.driver.send("a"*64,"meshcore-dm","private hello","m2")
  self.assertEqual(channel["status"],"custody")
  self.assertEqual(direct["status"],"delivered")
  self.assertTrue(direct["acknowledged"])
 def test_native_message_character_limit_is_enforced(self):
  with self.assertRaises(ValueError):self.driver.send("@channel","meshcore-0","x"*134,"too-long")
 def test_received_channel_event_becomes_normalized_event(self):
  callback=self.client.subscriptions[FakeEventType.CHANNEL_MSG_RECV]
  asyncio.run_coroutine_threadsafe(callback(Event("channel",{"channel_idx":0,"text":"hello","timestamp":1796900000})),self.driver.loop).result(timeout=3)
  events=self.driver.snapshot()["events"]
  self.assertEqual(events[0]["channel_id"],"meshcore-0")
  self.assertEqual(events[0]["transport"],"meshcore")
if __name__=="__main__":unittest.main()
