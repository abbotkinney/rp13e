"""Host gateway service for Meshtastic and MeshCore native companion stacks.

A driver is loaded on the gateway host via RLINK_NATIVE_DRIVER=module:factory.
The driver contract is intentionally tiny and testable: snapshot(), send().
Meshtastic's built-in optional driver uses the official meshtastic Python
client. MeshCore uses the host's MeshCore Companion bridge plugin so the
Companion stack, not R-LINK, owns BLE/serial framing and MAC.
"""
from __future__ import annotations
import importlib, json, math, os, secrets, sqlite3, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

MAX_BODY=32768
# Global release gate: native radio TX remains closed until reviewed security gates pass.
PRIVILEGED_RADIO_OPERATIONS_ENABLED=False

class DriverError(RuntimeError): pass

class MeshtasticDriver:
    def __init__(self, interface=None, port=None, host=None):
        try:
            if interface is not None:
                self.iface=interface
            elif port:
                from meshtastic.serial_interface import SerialInterface
                self.iface=SerialInterface(devPath=port)
            elif host:
                from meshtastic.tcp_interface import TCPInterface
                self.iface=TCPInterface(hostname=host)
            else: raise DriverError("Meshtastic requires RLINK_MESHTASTIC_PORT or RLINK_MESHTASTIC_HOST")
        except ImportError as e: raise DriverError("install meshtastic Python client on this gateway host") from e
        self._lock=threading.Lock()
        self.events=[]
        self.allowed_nodes=set()
        self.allowed_channels={0}
        try:
            from pubsub import pub
            pub.subscribe(self._on_receive, "meshtastic.receive")
        except ImportError:
            pass
    def _on_receive(self, packet, interface=None):
        try:
            decoded=packet.get("decoded",{})
            text=decoded.get("text")
            from_id=str(packet.get("fromId",packet.get("from", "unknown")))
            channel=str(packet.get("channel",0))
            event_id=str(packet.get("id") or __import__("hashlib").sha256(json.dumps(packet,sort_keys=True,default=str).encode()).hexdigest()[:24])
            privacy=os.environ.get("RLINK_MESHTASTIC_PRIVACY_CLASS","redacted")
            self.events.append({"event_id":event_id,"node_id":from_id,"channel_id":"meshtastic-"+channel,"direction":"rx","observed_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"payload_bytes":len(str(text or "").encode()),"delivery_state":"observed","rssi_dbm":packet.get("rxRssi"),"snr_db":packet.get("rxSnr"),"privacy_class":privacy,"payload_preview":str(text)[:180] if text and privacy in ("public","community") else None})
        except Exception:
            return
    def drain_events(self):
        with self._lock: events,self.events=self.events,[]
        return events
    def snapshot(self):
        nodes=[]
        self.allowed_nodes={str(node_id) for node_id in getattr(self.iface,"nodes",{})}
        for node_id,node in getattr(self.iface,"nodes",{}).items():
            user=node.get("user",{}) if isinstance(node,dict) else {}
            nodes.append({"node_id":str(node_id),"label":user.get("longName") or user.get("shortName") or str(node_id),"receive_enabled":True,"send_enabled":True})
        return {"nodes":nodes,"channels":[{"channel_id":"meshtastic-0","channel_label":"Primary","send_enabled":True,"channel_index":0}],"events":self.drain_events()}
    def authorize(self,destination,channel,payload):
        if channel!="meshtastic-0":raise PermissionError("Meshtastic channel is not configured")
        if destination!="@channel" and str(destination) not in self.allowed_nodes:raise PermissionError("Meshtastic destination is not in the native node inventory")
    def send(self, destination, channel, payload, message_id):
        if not hasattr(self.iface,"sendText"): raise DriverError("Meshtastic client has no sendText API")
        self.authorize(destination,channel,payload)
        if destination=="@channel":dest="^all"
        else:dest=str(destination)
        with self._lock:
            self.iface.sendText(payload,destinationId=dest,channelIndex=int(channel.rsplit("-",1)[-1]))
        return {"status":"custody","native_stack":"meshtastic-python","message_id":message_id}
    def close(self):
        close=getattr(self.iface,"close",None)
        if close:close()

class MeshCorePyDriver:
    """Direct native host integration using the official meshcore Python client."""
    def __init__(self, client=None, event_type=None):
        import asyncio
        self._asyncio=asyncio;self._lock=threading.Lock();self.events=[]
        self.loop=asyncio.new_event_loop()
        self.thread=threading.Thread(target=self.loop.run_forever,daemon=True);self.thread.start()
        self.client=client;self.EventType=event_type
        self.allowed_contacts=set()
        self.allowed_channels=set()
        if self.client is None:self._run(self._connect())
        else:
            self._register_subscriptions()
            self._run(self.client.start_auto_message_fetching())
    def _run(self,coro,timeout=20):
        return self._asyncio.run_coroutine_threadsafe(coro,self.loop).result(timeout=timeout)
    async def _connect(self):
        try:from meshcore import MeshCore, EventType
        except ImportError as e:raise DriverError("install the official MeshCore Python client: pip install meshcore") from e
        self.EventType=EventType
        port=os.environ.get("RLINK_MESHCORE_PORT")
        host=os.environ.get("RLINK_MESHCORE_HOST")
        ble=os.environ.get("RLINK_MESHCORE_BLE_ADDRESS")
        if port:self.client=await MeshCore.create_serial(port,int(os.environ.get("RLINK_MESHCORE_BAUD","115200")))
        elif host:self.client=await MeshCore.create_tcp(host,int(os.environ.get("RLINK_MESHCORE_TCP_PORT","4000")))
        elif ble:self.client=await MeshCore.create_ble(ble,pin=os.environ.get("RLINK_MESHCORE_BLE_PIN") or None)
        else:raise DriverError("set RLINK_MESHCORE_PORT, RLINK_MESHCORE_HOST or RLINK_MESHCORE_BLE_ADDRESS")
        self._register_subscriptions()
        await self.client.start_auto_message_fetching()
    def _register_subscriptions(self):
        async def channel_handler(event):
            p=event.payload or {};idx=int(p.get("channel_idx",0));text=str(p.get("text",""));ts=int(p.get("timestamp",time.time()))
            privacy=os.environ.get("RLINK_MESHCORE_PRIVACY_CLASS","redacted")
            event_id=__import__("hashlib").sha256(("mc|"+str(idx)+"|"+str(ts)+"|"+text).encode()).hexdigest()[:32]
            item={"event_id":event_id,"transport":"meshcore","node_id":"meshcore-channel","channel_id":"meshcore-"+str(idx),"direction":"rx","observed_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(ts)),"payload_bytes":len(text.encode()),"delivery_state":"observed","snr_db":p.get("snr"),"rssi_dbm":p.get("rssi"),"privacy_class":privacy,"payload_preview":text[:180] if privacy in ("public","community") else None}
            with self._lock:self.events.append(item)
        async def contact_handler(event):
            p=event.payload or {};prefix=str(p.get("pubkey_prefix","unknown"));text=str(p.get("text",""));ts=int(p.get("timestamp",time.time()))
            contact=self.client.get_contact_by_key_prefix(prefix) or {};node=str(contact.get("public_key") or prefix)
            event_id=__import__("hashlib").sha256(("mc-dm|"+node+"|"+str(ts)+"|"+text).encode()).hexdigest()[:32]
            item={"event_id":event_id,"transport":"meshcore","node_id":node,"channel_id":"meshcore-dm","direction":"rx","observed_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(ts)),"payload_bytes":len(text.encode()),"delivery_state":"observed","privacy_class":"private","payload_preview":None}
            with self._lock:self.events.append(item)
        self.client.subscribe(self.EventType.CHANNEL_MSG_RECV,channel_handler)
        self.client.subscribe(self.EventType.CONTACT_MSG_RECV,contact_handler)
    async def _snapshot(self):
        contacts_result=await self.client.commands.get_contacts()
        contacts={} if contacts_result.type==self.EventType.ERROR else (contacts_result.payload or {})
        nodes=[]
        self.allowed_contacts=set()
        for key,contact in contacts.items():
            public_key=str(contact.get("public_key") or key)
            self.allowed_contacts.add(public_key)
            nodes.append({"node_id":public_key,"label":contact.get("adv_name") or public_key[:12],"callsign":contact.get("adv_name") or "","receive_enabled":True,"send_enabled":bool(public_key)})
        channels=[]
        for idx in range(8):
            result=await self.client.commands.get_channel(idx)
            if result.type==self.EventType.ERROR:continue
            info=result.payload or {};name=str(info.get("name") or info.get("channel_name") or "")
            if name:
                self.allowed_channels.add(idx)
                channels.append({"channel_id":"meshcore-"+str(idx),"channel_label":name,"channel_index":idx,"send_enabled":True})
        channels.append({"channel_id":"meshcore-dm","channel_label":"Direct messages","send_enabled":True})
        with self._lock:events,self.events=self.events,[]
        return {"nodes":nodes,"channels":channels,"events":events}
    def snapshot(self):return self._run(self._snapshot())
    async def _send(self,destination,channel,payload,message_id):
        if len(payload)>133:raise ValueError("MeshCore message exceeds 133-character native limit")
        if destination=="@channel":
            if not channel.startswith("meshcore-") or channel=="meshcore-dm":raise PermissionError("select a MeshCore channel")
            idx=int(channel.split("-",1)[1])
            if idx not in self.allowed_channels:raise PermissionError("MeshCore channel is not in the native channel inventory")
            result=await self.client.commands.send_chan_msg(idx,payload)
            if result.type==self.EventType.ERROR:raise DriverError(str(result.payload))
            return {"status":"custody","native_stack":"meshcore_py","message_id":message_id,"channel_index":idx}
        if channel!="meshcore-dm":raise PermissionError("MeshCore direct contacts require the Direct messages logical channel")
        if destination not in self.allowed_contacts:raise PermissionError("MeshCore destination is not in the native contact inventory")
        result=await self.client.commands.send_msg(destination,payload)
        if result.type==self.EventType.ERROR:raise DriverError(str(result.payload))
        expected=(result.payload or {}).get("expected_ack")
        if expected:
            ack=await self.client.wait_for_event(self.EventType.ACK,attribute_filters={"code":expected.hex()},timeout=float(os.environ.get("RLINK_MESHCORE_ACK_TIMEOUT","8")))
            if ack:return {"status":"delivered","native_stack":"meshcore_py","message_id":message_id,"acknowledged":True}
        return {"status":"custody","native_stack":"meshcore_py","message_id":message_id,"acknowledged":False}
    def authorize(self,destination,channel,payload):
        if len(payload)>133:raise ValueError("MeshCore message exceeds 133-character native limit")
        if destination=="@channel":
            if not channel.startswith("meshcore-") or channel=="meshcore-dm":raise PermissionError("select a MeshCore channel")
            if int(channel.split("-",1)[1]) not in self.allowed_channels:raise PermissionError("MeshCore channel is not in the native channel inventory")
        else:
            if channel!="meshcore-dm":raise PermissionError("MeshCore direct contacts require the Direct messages logical channel")
            if destination not in self.allowed_contacts:raise PermissionError("MeshCore destination is not in the native contact inventory")
    def send(self,destination,channel,payload,message_id):
        self.authorize(destination,channel,payload)
        return self._run(self._send(destination,channel,payload,message_id),timeout=30)
    def close(self):
        if self.client:
            try:self._run(self.client.disconnect(),timeout=5)
            except Exception:pass
        self.loop.call_soon_threadsafe(self.loop.stop)

class MeshCoreCompanionDriver:
    """Adapter for an independently running MeshCore Companion host bridge.

    Bridge endpoints: GET /api/v1/state, POST /api/v1/channel/send.
    The bridge must use the official MeshCore Companion/native library and
    return custody only after its native queue accepts the datagram.
    """
    def __init__(self, base_url, token):
        if not base_url or not token: raise DriverError("MeshCore Companion bridge URL and token are required")
        import urllib.request
        self.base=base_url.rstrip("/");self.token=token;self.allowed_channels=set()
    def _request(self,path,body=None):
        import urllib.request
        data=json.dumps(body).encode() if body is not None else None
        req=urllib.request.Request(self.base+path,data=data,headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=8) as r:return json.loads(r.read() or b"{}")
    def snapshot(self):
        state=self._request("/api/v1/state")
        self.allowed_channels={str(c.get("channel_id")) for c in state.get("channels",[])}
        return {"nodes":[{**n,"send_enabled":False} for n in state.get("contacts",[])],"channels":[{**c,"send_enabled":True} for c in state.get("channels",[])],"events":state.get("events",[]),"observations":state.get("observations",[])}
    def authorize(self,destination,channel,payload):
        if destination!="@channel": raise PermissionError("MeshCore adapter supports channel messages only; per-node unicast is not advertised")
        if channel not in self.allowed_channels:raise PermissionError("MeshCore channel is not in the Companion inventory")
    def send(self,destination,channel,payload,message_id):
        self.authorize(destination,channel,payload)
        result=self._request("/api/v1/channel/send",{"channel_id":channel,"text":payload,"message_id":message_id,"idempotency_key":message_id})
        if result.get("status") not in ("custody","delivered"): raise DriverError("MeshCore Companion did not accept the datagram")
        return {"status":result["status"],"native_stack":"meshcore-companion","message_id":message_id}

def load_driver():
    kind=os.environ.get("RLINK_NATIVE_DRIVER","").lower()
    if kind=="meshtastic": return MeshtasticDriver(port=os.environ.get("RLINK_MESHTASTIC_PORT"),host=os.environ.get("RLINK_MESHTASTIC_HOST"))
    if kind=="meshcore":
        if any(os.environ.get(k) for k in ("RLINK_MESHCORE_PORT","RLINK_MESHCORE_HOST","RLINK_MESHCORE_BLE_ADDRESS")):return MeshCorePyDriver()
        return MeshCoreCompanionDriver(os.environ.get("RLINK_MESHCORE_BRIDGE_URL"),os.environ.get("RLINK_MESHCORE_BRIDGE_TOKEN"))
    spec=os.environ.get("RLINK_NATIVE_DRIVER_FACTORY","")
    if not spec or ":" not in spec: raise DriverError("set RLINK_NATIVE_DRIVER=meshtastic|meshcore or RLINK_NATIVE_DRIVER_FACTORY=module:factory")
    module,name=spec.split(":",1);return getattr(importlib.import_module(module),name)()

class SendJournal:
    """Persist send intents before native I/O; never blindly replay an uncertain send."""
    def __init__(self,path):
        self.db=sqlite3.connect(path,check_same_thread=False);self.lock=threading.Lock()
        self.db.execute("CREATE TABLE IF NOT EXISTS sends(message_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,status TEXT NOT NULL,result TEXT,updated REAL NOT NULL)")
        self.db.commit()
    def begin(self,message_id,payload_hash):
        with self.lock:
            row=self.db.execute("SELECT payload_hash,status,result FROM sends WHERE message_id=?",(message_id,)).fetchone()
            if row:
                if row[0]!=payload_hash: raise ValueError("message_id reused with different payload")
                if row[1]=="complete": return json.loads(row[2])
                raise RuntimeError("previous send intent is unresolved; operator reconciliation required")
            self.db.execute("INSERT INTO sends VALUES(?,?, 'sending',NULL,?)",(message_id,payload_hash,time.time()));self.db.commit()
            return None
    def complete(self,message_id,result):
        with self.lock:
            self.db.execute("UPDATE sends SET status='complete',result=?,updated=? WHERE message_id=?",(json.dumps(result),time.time(),message_id));self.db.commit()

class NativeHandler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,status,obj):
        b=json.dumps(obj,separators=(",",":")).encode();self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
    def authorized(self):
        h=self.headers.get("Authorization","")
        return h.startswith("Bearer ") and secrets.compare_digest(h[7:],self.server.token)
    def do_GET(self):
        if not self.authorized():return self.reply(401,{"error":"native adapter token required"})
        if urlparse(self.path).path=="/health":return self.reply(200,{"ok":True,"transport":self.server.transport})
        if urlparse(self.path).path=="/api/v1/state":
            try:return self.reply(200,self.server.driver.snapshot())
            except Exception as e:return self.reply(503,{"error":str(e)})
        return self.reply(404,{"error":"not found"})
    def do_POST(self):
        if not self.authorized():return self.reply(401,{"error":"native adapter token required"})
        if urlparse(self.path).path!="/api/v1/send":return self.reply(404,{"error":"not found"})
        if not PRIVILEGED_RADIO_OPERATIONS_ENABLED:return self.reply(403,{"error":"privileged radio operations disabled by release gate"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if n<=0 or n>MAX_BODY:raise ValueError("invalid request size")
            d=json.loads(self.rfile.read(n))
            expiry=float(d.get("expires_at",0))
            if not math.isfinite(expiry) or expiry<=time.time():return self.reply(410,{"error":"message expired"})
            mid=str(d.get("message_id",""));payload=d.get("payload","")
            if not mid or len(mid)>96 or not isinstance(payload,str) or not payload or len(payload.encode())>self.server.max_payload:raise ValueError("invalid message")
            import hashlib
            authorize=getattr(self.server.driver,"authorize",None)
            if authorize:authorize(str(d.get("destination_id","")),str(d.get("channel_id","")),payload)
            fingerprint=hashlib.sha256(json.dumps({k:d.get(k) for k in ("destination_id","channel_id","payload")},sort_keys=True).encode()).hexdigest()
            cached=self.server.journal.begin(mid,fingerprint)
            if cached is not None:return self.reply(200,{**cached,"idempotent_replay":True})
            result=self.server.driver.send(str(d.get("destination_id","")),str(d.get("channel_id","")),payload,mid)
            self.server.journal.complete(mid,result)
            return self.reply(202,result)
        except PermissionError as e:return self.reply(403,{"error":str(e)})
        except Exception as e:return self.reply(400,{"error":str(e)})

def serve(driver=None):
    driver=driver or load_driver()
    transport=os.environ.get("RLINK_TRANSPORT",os.environ.get("RLINK_NATIVE_DRIVER","")).lower()
    if transport not in ("meshtastic","meshcore"):raise DriverError("RLINK_TRANSPORT must be meshtastic or meshcore")
    token=os.environ.get("RLINK_NATIVE_ADAPTER_TOKEN","")
    if len(token)<24:raise DriverError("RLINK_NATIVE_ADAPTER_TOKEN must be at least 24 characters")
    server=ThreadingHTTPServer((os.environ.get("RLINK_NATIVE_BIND","127.0.0.1"),int(os.environ.get("RLINK_NATIVE_PORT","8790"))),NativeHandler)
    server.driver=driver;server.transport=transport;server.token=token;server.max_payload=int(os.environ.get("RLINK_MAX_PAYLOAD_BYTES","180"))
    server.journal=SendJournal(os.environ.get("RLINK_NATIVE_JOURNAL_PATH","rlink-native-journal.sqlite3"))
    try:server.serve_forever()
    finally:
        server.server_close()
        close=getattr(driver,"close",None)
        if close:close()

if __name__=="__main__":serve()
