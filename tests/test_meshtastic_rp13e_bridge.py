import unittest
from meshtastic_rp13e_bridge import MeshtasticRP13EBridge, MeshtasticTransportError, encode_x256, PRIVATE_APP
from rp13e_x256 import PeerSecurity

INNER = bytes.fromhex("23000a0101ff80000200030004")
def peer():
    return PeerSecurity(10, bytes(range(32)), 1, 0xFB180345, 0x937DC353, frozenset({0,1}), True, 0)

class FakeInterface:
    def __init__(self): self.calls=[]
    def sendData(self, data, **kwargs):
        self.calls.append((data, kwargs))
        return {"id": 7}

class AdapterTests(unittest.TestCase):
    def test_encode_exact_19_bytes(self):
        wire=encode_x256(peer(), 0x43, 1, INNER)
        self.assertEqual(len(wire),19)
        self.assertEqual(wire[:3].hex(),"430001")

    def test_reject_wrong_sender(self):
        wrong=bytes.fromhex("23000b0101ff80000200030004")
        with self.assertRaises(MeshtasticTransportError):
            encode_x256(peer(),0x43,1,wrong)

    def test_send_private_app(self):
        iface=FakeInterface()
        bridge=MeshtasticRP13EBridge(iface,{10:peer()})
        bridge.send(peer(),INNER,counter=1,ctx_sel=1)
        payload,opts=iface.calls[0]
        self.assertEqual(len(payload),19)
        self.assertEqual(opts["portNum"],PRIVATE_APP)
        self.assertEqual(opts["destinationId"],"^all")

    def test_receive_authenticates_before_delivery(self):
        p=peer()
        wire=encode_x256(p,0x43,1,INNER)
        seen=[]
        bridge=MeshtasticRP13EBridge(object(),{10:p},on_envelope=lambda env,pkt:seen.append(env))
        packet={"decoded":{"data":{"portnum":int(PRIVATE_APP),"payload":wire}}}
        result=bridge.handle_packet(packet)
        self.assertEqual(result.sender_id,10)
        self.assertEqual(len(seen),1)

    def test_tamper_rejected(self):
        p=peer()
        wire=bytearray(encode_x256(p,0x43,1,INNER)); wire[-1]^=1
        bridge=MeshtasticRP13EBridge(object(),{10:p})
        packet={"decoded":{"data":{"portnum":int(PRIVATE_APP),"payload":bytes(wire)}}}
        self.assertIsNone(bridge.handle_packet(packet))
        self.assertEqual(bridge.last_error,"DROP_AUTH_FAILED")

    def test_non_private_port_ignored(self):
        bridge=MeshtasticRP13EBridge(object(),{10:peer()})
        self.assertIsNone(bridge.handle_packet({"decoded":{"data":{"portnum":1,"payload":b"x"}}}))

if __name__ == "__main__": unittest.main()
