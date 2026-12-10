"""Reticulum/RNode runtime adapter using an existing local Reticulum shared instance.
Requires the RNS Python package and a configured rnsd/Reticulum shared instance.
"""
import hmac, json, os, re, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HASH=re.compile(r"^[0-9a-fA-F]{32}$")
class ReticulumAdapter:
    def __init__(self,config_dir=None,allowlist=None,app_name="rlink",aspects=("gateway","message"),link_timeout=20,receipt_timeout=30):
        try:import RNS
        except ImportError as e:raise RuntimeError("Install rns from requirements-reticulum.txt on this gateway host") from e
        self.RNS=RNS
        self.rns=RNS.Reticulum(configdir=config_dir or os.environ.get("RETICULUM_CONFIG_DIR"),require_shared_instance=True)
        self.allowlist=set((allowlist or json.loads(os.environ.get("RLINK_RETICULUM_DESTINATIONS","[]"))))
        if not self.allowlist:raise ValueError("RLINK_RETICULUM_DESTINATIONS must contain explicitly authorized destination hashes")
        for h in self.allowlist:
            if not HASH.fullmatch(h):raise ValueError("Reticulum destination hashes must be 32 hexadecimal characters")
        self.app_name=app_name;self.aspects=tuple(aspects);self.channel_id=".".join((app_name,*self.aspects));self.link_timeout=link_timeout;self.receipt_timeout=receipt_timeout
        self.links={};self.lock=threading.RLock();self.inbound=[]
    def _open_link(self,destination_hash):
        if destination_hash not in self.allowlist:raise PermissionError("destination not allowlisted")
        raw=bytes.fromhex(destination_hash)
        if not self.RNS.Transport.has_path(raw):
            self.RNS.Transport.request_path(raw)
            deadline=time.monotonic()+self.link_timeout
            while not self.RNS.Transport.has_path(raw) and time.monotonic()<deadline:time.sleep(0.25)
        if not self.RNS.Transport.has_path(raw):raise TimeoutError("Reticulum path was not discovered")
        identity=self.RNS.Identity.recall(raw)
        if identity is None:raise TimeoutError("Reticulum identity was not available after path discovery")
        destination=self.RNS.Destination(identity,self.RNS.Destination.OUT,self.RNS.Destination.SINGLE,self.app_name,*self.aspects)
        established=threading.Event();closed=threading.Event()
        def on_established(link):
            def received(data,packet):
                rssi=packet.get_rssi() if hasattr(packet,"get_rssi") else None
                snr=packet.get_snr() if hasattr(packet,"get_snr") else None
                with self.lock:self.inbound.append({"source_id":destination_hash,"payload":bytes(data),"received_at":time.time(),"rssi_dbm":rssi,"snr_db":snr})
            link.set_packet_callback(received)
            established.set()
        def on_closed(link):closed.set()
        link=self.RNS.Link(destination,established_callback=on_established,closed_callback=on_closed)
        if not established.wait(self.link_timeout):raise TimeoutError("Reticulum link establishment timed out")
        with self.lock:self.links[destination_hash]=(link,closed)
        return link
    def send(self,destination_hash,payload):
        if destination_hash not in self.allowlist:raise PermissionError("destination not allowlisted")
        if not isinstance(payload,bytes) or not payload or len(payload)>383:raise ValueError("Reticulum encrypted packet payload must be 1..383 bytes")
        with self.lock:
            pair=self.links.get(destination_hash)
            link=pair[0] if pair and not pair[1].is_set() else None
        if link is None:link=self._open_link(destination_hash)
        packet=self.RNS.Packet(link,payload)
        receipt=packet.send()
        if receipt is False:return {"status":"failed","error":"Reticulum refused packet"}
        completed=threading.Event()
        receipt.set_delivery_callback(lambda r:completed.set())
        receipt.set_timeout_callback(lambda r:completed.set())
        receipt.set_timeout(self.receipt_timeout)
        if receipt.get_status() in (self.RNS.PacketReceipt.DELIVERED,self.RNS.PacketReceipt.FAILED,self.RNS.PacketReceipt.CULLED):completed.set()
        completed.wait(self.receipt_timeout+1)
        status=receipt.get_status()
        if status==self.RNS.PacketReceipt.DELIVERED:state="delivered"
        elif status in (self.RNS.PacketReceipt.FAILED,self.RNS.PacketReceipt.CULLED):state="failed"
        else:state="custody"
        rtt=receipt.get_rtt()
        route={"destination_id":destination_hash,"next_hop_id":"reticulum-route:"+destination_hash,
          "transport":"reticulum-rnode","latency_ms":int(rtt*1000) if rtt is not None else 0}
        return {"status":state,"route_observation":route}
    def receive_events(self):
        with self.lock:
            events=self.inbound[:];self.inbound.clear()
        return events

class Handler(BaseHTTPRequestHandler):
    adapter=None
    token=None
    def log_message(self,fmt,*args):print("Reticulum adapter: "+fmt%args,flush=True)
    def reply(self,code,obj):
        b=json.dumps(obj).encode();self.send_response(code);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self):
        if self.path=="/health":return self.reply(200,{"ok":True,"adapter":"reticulum-rnode"})
        self.reply(404,{"error":"not found"})
    def do_POST(self):
        if self.path!="/api/v1/send":return self.reply(404,{"error":"not found"})
        supplied=self.headers.get("Authorization","")
        if not self.token or not hmac.compare_digest(supplied,"Bearer "+self.token):return self.reply(401,{"error":"native adapter token required"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if n<1 or n>8192:return self.reply(413,{"error":"request too large"})
            data=json.loads(self.rfile.read(n))
            dest=str(data.get("destination_id",""))
            expires=float(data.get("expires_at",0))
            if expires and expires<time.time():return self.reply(410,{"error":"message expired"})
            if data.get("channel_id")!=self.adapter.channel_id:return self.reply(403,{"error":"channel_id is not mapped to this Reticulum destination aspect"})
            result=self.adapter.send(dest,str(data.get("payload","")).encode("utf-8"))
            return self.reply(200,result)
        except PermissionError as e:return self.reply(403,{"error":str(e)})
        except TimeoutError as e:return self.reply(504,{"error":str(e)})
        except Exception as e:return self.reply(400,{"error":str(e)})

def main():
    adapter=ReticulumAdapter()
    Handler.adapter=adapter;Handler.token=os.environ["RLINK_NATIVE_ADAPTER_TOKEN"]
    bind=os.environ.get("RLINK_NATIVE_ADAPTER_BIND","127.0.0.1");port=int(os.environ.get("RLINK_NATIVE_ADAPTER_PORT","8790"))
    print("R-LINK Reticulum adapter on %s:%d (local shared instance)"%(bind,port),flush=True)
    ThreadingHTTPServer((bind,port),Handler).serve_forever()
if __name__=="__main__":main()
