"""Read-only local dashboard/API for RP-13E and Meshtastic."""
from __future__ import annotations
import argparse, json, threading, time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from meshtastic_rp13e_bridge import MeshtasticRP13EBridge
from rp13e_x256 import PeerSecurity

ROOT=Path(__file__).resolve().parent
WEB_ROOT=ROOT/"web"

class DashboardState:
    def __init__(self):
        self.lock=threading.RLock(); self.started=time.time(); self.interface=None; self.bridge=None
        self.events=deque(maxlen=200); self.rx_packets=0; self.rp13e_accepted=0; self.rp13e_rejected=0
        self.last_error=None; self.connection="offline"; self.peer_count=0
    def add_event(self,kind,detail,**extra):
        with self.lock: self.events.appendleft({"time":time.time(),"kind":kind,"detail":detail,**extra})
    def on_envelope(self,envelope,packet):
        with self.lock: self.rp13e_accepted+=1
        self.add_event("accepted","Authenticated RP-13E x256 envelope",sender_id=envelope.sender_id,
                       ctx_sel=envelope.ctx_sel,counter=envelope.counter,inner_hex=envelope.inner_frame.hex())
    def snapshot(self):
        with self.lock:
            nodes=[]; source=getattr(self.interface,"nodes",{}) if self.interface else {}
            if isinstance(source,dict):
                for node_id,node in source.items():
                    user=node.get("user") or {}
                    nodes.append({"id":node_id,"long_name":user.get("longName") or user.get("shortName") or node_id,
                                  "short_name":user.get("shortName",""),"hw_model":user.get("hwModel",""),
                                  "snr":node.get("snr"),"last_heard":node.get("lastHeard")})
            if self.bridge:
                self.rp13e_accepted=self.bridge.accepted; self.rp13e_rejected=self.bridge.rejected
                self.last_error=self.bridge.last_error
            return {"service":"RP-13E Meshtastic local bridge","mode":"read-only","connection":self.connection,
                    "uptime_s":int(time.time()-self.started),"node_count":len(nodes),"nodes":nodes,
                    "peer_count":self.peer_count,"rx_packets":self.rx_packets,"rp13e_accepted":self.rp13e_accepted,
                    "rp13e_rejected":self.rp13e_rejected,"last_error":self.last_error,"events":list(self.events)}

def load_peers(path):
    if not path: return {}
    raw=json.loads(Path(path).read_text(encoding="utf-8")); peers={}
    for item in raw.get("peers",[]):
        p=PeerSecurity(sender_id=int(item["sender_id"]),psk=bytes.fromhex(item["psk_hex"]),
          key_epoch=int(item["key_epoch"]),table_hash=int(item["table_hash"],0) if isinstance(item["table_hash"],str) else int(item["table_hash"]),
          dict_crc32=int(item["dict_crc32"],0) if isinstance(item["dict_crc32"],str) else int(item["dict_crc32"]),
          allowed_ctx_sel=frozenset(int(x) for x in item["allowed_ctx_sel"]),
          require_rp13e=bool(item.get("require_rp13e",True)),last_rx_ctr=int(item.get("last_rx_ctr",0)))
        if len(p.psk)!=32: raise ValueError(f"peer {p.sender_id}: PSK must be 32 bytes")
        if p.sender_id in peers: raise ValueError(f"duplicate sender_id {p.sender_id}")
        peers[p.sender_id]=p
    return peers

def attach_meshtastic(state,serial_port,peers):
    from pubsub import pub
    from meshtastic.serial_interface import SerialInterface
    iface=SerialInterface(devPath=serial_port) if serial_port else SerialInterface()
    state.interface=iface; state.connection="connected"; state.peer_count=len(peers)
    bridge=MeshtasticRP13EBridge(iface,peers,on_envelope=state.on_envelope); state.bridge=bridge
    def receive(packet,interface=None):
        with state.lock: state.rx_packets+=1
        result=bridge.handle_packet(packet)
        if result is None:
            decoded=packet.get("decoded") or {}; data=decoded.get("data") or {}
            if data.get("portnum",decoded.get("portnum"))==256:
                state.add_event("rejected",bridge.last_error or "Unrecognized/invalid RP-13E payload")
    pub.subscribe(receive,"meshtastic.receive")
    state.add_event("connected","Meshtastic serial interface connected",peers=len(peers))
    return iface

def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        server_version="RP13EDashboard/0.1"
        def log_message(self,fmt,*args): print("[dashboard] "+(fmt%args))
        def json_response(self,obj,status=200):
            body=json.dumps(obj,separators=(",",":")).encode()
            self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Cache-Control","no-store"); self.send_header("Content-Length",str(len(body)))
            self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            path=urlparse(self.path).path
            if path=="/api/health": return self.json_response({"ok":True,"service":"rp13e-dashboard"})
            if path=="/api/status": return self.json_response(state.snapshot())
            if path=="/api/nodes":
                s=state.snapshot(); return self.json_response({"nodes":s["nodes"],"count":s["node_count"]})
            if path=="/api/events": return self.json_response({"events":state.snapshot()["events"]})
            if path in ("/","/index.html"):
                data=(WEB_ROOT/"index.html").read_bytes(); self.send_response(200)
                self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Cache-Control","no-store")
                self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data); return
            return self.json_response({"error":"not_found"},404)
        def do_POST(self):
            return self.json_response({"error":"read_only","message":"Packet transmission and configuration are disabled."},405)
    return Handler

def main():
    ap=argparse.ArgumentParser(description="Read-only RP-13E/Meshtastic dashboard")
    ap.add_argument("--listen",default="127.0.0.1",help="default loopback; 0.0.0.0 explicitly enables trusted-LAN access")
    ap.add_argument("--port",type=int,default=8765); ap.add_argument("--serial-port")
    ap.add_argument("--peers",help="private peer provisioning JSON; keep PSKs out of Git")
    a=ap.parse_args(); state=DashboardState(); peers=load_peers(a.peers)
    if a.serial_port is not None or a.peers is not None:
        try: attach_meshtastic(state,a.serial_port,peers)
        except Exception as exc:
            state.connection="error"; state.add_event("error",f"{type(exc).__name__}: {exc}"); print(f"Meshtastic connection failed: {exc}")
    else: state.add_event("info","Dashboard-only mode; no radio connected")
    server=ThreadingHTTPServer((a.listen,a.port),make_handler(state))
    print(f"RP-13E dashboard at http://{a.listen}:{a.port}/ (READ-ONLY)")
    if a.listen!="127.0.0.1": print("WARNING: LAN access enabled; use only on a trusted private network.")
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        server.server_close()
        if state.interface: state.interface.close()

if __name__=="__main__": main()
