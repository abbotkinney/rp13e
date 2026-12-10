import unittest
from native_host_gateway import MeshtasticDriver, MeshCorePyDriver

class FakeMeshtastic:
 def __init__(self):self.nodes={"!abc":{"user":{"longName":"Node A"}}};self.sent=[]
 def sendText(self,text,destinationId=None,channelIndex=0):self.sent.append((text,destinationId,channelIndex))
 def close(self):pass

class FakeEventType:
 ERROR="error";CHANNEL_MSG_RECV="channel";CONTACT_MSG_RECV="contact";ACK="ack"
class Event:
 def __init__(self,kind,payload=None):self.type=kind;self.payload=payload or {}
class FakeCommands:
 async def get_contacts(self):return Event("contacts",{"k":{"public_key":"a"*64,"adv_name":"A"}})
 async def get_channel(self,idx):return Event("channel_info",{"name":"ch"}) if idx==0 else Event("error")
 async def send_chan_msg(self,idx,text):return Event("msg_ok")
 async def send_msg(self,dst,text):return Event("msg_sent",{"expected_ack":b"\x01"})
class FakeMesh:
 def __init__(self):self.commands=FakeCommands()
 def subscribe(self,*a,**k):return None
 async def start_auto_message_fetching(self):pass
 async def wait_for_event(self,*a,**k):return Event("ack")
 def get_contact_by_key_prefix(self,p):return {"public_key":"a"*64}
 async def disconnect(self):pass

class NativePolicyTests(unittest.TestCase):
 def test_meshtastic_requires_inventory_and_valid_channel(self):
  iface=FakeMeshtastic();driver=MeshtasticDriver(interface=iface);driver.snapshot()
  driver.send("!abc","meshtastic-0","hello","m1")
  self.assertEqual(iface.sent[0][1],"!abc")
  with self.assertRaises(PermissionError):driver.send("!missing","meshtastic-0","hello","m2")
  with self.assertRaises(PermissionError):driver.send("!abc","meshtastic-1","hello","m3")
  driver.close()
 def test_meshcore_requires_known_contact_and_channel(self):
  driver=MeshCorePyDriver(client=FakeMesh(),event_type=FakeEventType)
  try:
   driver.snapshot()
   with self.assertRaises(PermissionError):driver.send("b"*64,"meshcore-dm","hello","m1")
   with self.assertRaises(PermissionError):driver.send("@channel","meshcore-1","hello","m2")
  finally:driver.close()
if __name__=="__main__":unittest.main()
