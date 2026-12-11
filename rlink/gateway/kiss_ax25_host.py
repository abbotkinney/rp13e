"""KISS/AX.25 host adapter service for an already-configured TNC."""
import os, threading, time, hashlib
from http.server import ThreadingHTTPServer
from native_host_gateway import NativeHandler, SendJournal
from kiss_ax25_gateway import KISSAX25Gateway

class KISSDriver:
    def __init__(self):
        self.callsign=os.environ["RLINK_HAM_CALLSIGN"].upper()
        self.allowed=[x.strip().upper() for x in os.environ.get("RLINK_HAM_DEST_ALLOWLIST","").split(",") if x.strip()]
        self.tx_enabled=os.environ.get("RLINK_HAM_TX_ENABLED","0")=="1"
        self.operator_token=os.environ.get("RLINK_HAM_OPERATOR_TX_TOKEN","")
        if self.tx_enabled and len(self.operator_token)<24:raise ValueError("ham TX requires a 24+ character local operator token")
        self.link=KISSAX25Gateway(os.environ.get("RLINK_KISS_HOST","127.0.0.1"),int(os.environ.get("RLINK_KISS_PORT","8001")),self.callsign,self.allowed,self.tx_enabled,self.operator_token,tuple(x for x in os.environ.get("RLINK_HAM_DIGIPEATERS","").split(",") if x))
        self.events=[];self.nodes={};self.running=True
        self.thread=threading.Thread(target=self._receive,daemon=True);self.thread.start()
    def _receive(self):
        while self.running:
            try:
                for frame in self.link.receive():
                    src=frame["source"];self.nodes[src]=True
                    text=frame["payload"];privacy=os.environ.get("RLINK_HAM_PRIVACY_CLASS","redacted")
                    self.events.append({"event_id":hashlib.sha256((src+frame["observed_at"]+text).encode()).hexdigest()[:32],"node_id":src,"channel_id":"ham-kiss-ui","direction":"rx","observed_at":frame["observed_at"],"payload_bytes":len(text.encode()),"delivery_state":"observed","privacy_class":privacy,"payload_preview":text[:180] if privacy in ("public","community") else None})
            except (OSError,TimeoutError):
                time.sleep(1)
            except Exception:
                time.sleep(1)
    def snapshot(self):
        events,self.events=self.events,[]
        names=sorted(set(self.allowed)|set(self.nodes))
        return {"nodes":[{"node_id":n,"label":n,"callsign":n,"receive_enabled":True,"send_enabled":self.tx_enabled and n in self.allowed} for n in names],"channels":[{"channel_id":"ham-kiss-ui","channel_label":"AX.25 UI / plaintext","send_enabled":self.tx_enabled}],"events":events}
    def authorize(self,destination,channel,payload):
        if channel!="ham-kiss-ui":raise PermissionError("unsupported AX.25 channel")
        if not self.tx_enabled:raise PermissionError("ham TX disabled by operator configuration")
        if str(destination).upper() not in self.allowed:raise PermissionError("destination callsign not allowlisted")
        if not isinstance(payload,str) or not payload or len(payload.encode("ascii","strict"))>180:raise ValueError("AX.25 message must be 1..180 printable ASCII bytes")
    def send(self,destination,channel,payload,message_id):
        self.authorize(destination,channel,payload)
        return self.link.send_plaintext(destination,payload,self.operator_token)
    def close(self):
        self.running=False;self.link.close()

def main():
    driver=KISSDriver();token=os.environ.get("RLINK_NATIVE_ADAPTER_TOKEN","")
    if len(token)<24:raise ValueError("RLINK_NATIVE_ADAPTER_TOKEN must be at least 24 characters")
    server=ThreadingHTTPServer((os.environ.get("RLINK_NATIVE_BIND","127.0.0.1"),int(os.environ.get("RLINK_NATIVE_PORT","8790"))),NativeHandler)
    server.driver=driver;server.transport="ham-kiss";server.token=token;server.max_payload=180
    server.journal=SendJournal(os.environ.get("RLINK_NATIVE_JOURNAL_PATH","rlink-ham-journal.sqlite3"))
    try:server.serve_forever()
    finally:server.server_close();driver.close()
if __name__=="__main__":main()
