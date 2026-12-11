import unittest
from kiss_ax25_gateway import *
class KISSTests(unittest.TestCase):
 def test_ax25_round_trip(self):
  frame=encode_ax25_ui("N0CALL-7","APRS",b"VENICE TEST")
  decoded=decode_ax25_ui(frame)
  self.assertEqual(decoded["source"],"N0CALL-7");self.assertEqual(decoded["destination"],"APRS");self.assertEqual(decoded["payload"],"VENICE TEST")
 def test_kiss_escape_round_trip(self):
  frame=encode_ax25_ui("N0CALL","APRS",bytes([0x41,0x42,0x43]))
  self.assertEqual(kiss_decode(kiss_encode(frame)),(0,frame))
 def test_rejects_non_plaintext(self):
  with self.assertRaises(KISSError):encode_ax25_ui("N0CALL","APRS",b"\x00\x01")
 def test_tx_requires_operator_unlock_and_allowlist(self):
  gw=KISSAX25Gateway("127.0.0.1",8001,"N0CALL",["APRS"],tx_enabled=False,operator_token="secret")
  with self.assertRaises(PermissionError):gw.send_plaintext("APRS","hello","secret")
  gw.tx_enabled=True
  with self.assertRaises(PermissionError):gw.send_plaintext("APRS","hello","bad")
  with self.assertRaises(PermissionError):gw.send_plaintext("OTHER","hello","secret")
if __name__=="__main__":unittest.main()
