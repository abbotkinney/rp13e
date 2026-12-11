#!/usr/bin/env python3
"""Dependency-free R-LINK gateway collector. No radio drivers; gateways own all transports."""
import hashlib, hmac, json, os, sqlite3, time, sys, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote
from pathlib import Path
# Resolve the shared regional codec in source checkout and container layouts.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "regional"))
from rtile import normalize_node_location, capacity_summary, public_record

DB=os.environ.get("RLINK_DB_PATH","/data/rlink.sqlite3")
BIND=os.environ.get("RLINK_BIND","127.0.0.1")
PORT=int(os.environ.get("RLINK_PORT","8787"))
MAX_BODY=256*1024

def sse_resume_cursor(path, last_event_id=None):
    """Resolve SSE replay cursor, preferring the standard reconnect header."""
    query_cursor=parse_qs(urlparse(path).query).get("after",["0"])[0]
    raw=last_event_id if last_event_id not in (None,"") else query_cursor
    try:
        cursor=int(raw)
    except (TypeError,ValueError):
        try:cursor=int(query_cursor)
        except (TypeError,ValueError):cursor=0
    if cursor < 0 or cursor > (2**63 - 1):
        return 0
    return cursor

# Hard release gate: deliberately not environment-overridable. No outbound radio
# operations until signed lease enforcement and production security gates exist.
PRIVILEGED_RADIO_OPERATIONS_ENABLED=False
def token_map():
    try:return json.loads(os.environ.get("RLINK_GATEWAY_TOKEN_SHA256","{}"))
    except json.JSONDecodeError:return {}
def digest(value):return hashlib.sha256(value.encode()).hexdigest()
def auth(handler,expected):
    supplied=handler.headers.get("Authorization","")
    token=supplied[7:] if supplied.startswith("Bearer ") else ""
    return bool(token and expected and hmac.compare_digest(digest(token),expected))
def db():
    Path(DB).parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB,timeout=10);c.row_factory=sqlite3.Row
    c.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS gateways(gateway_id TEXT PRIMARY KEY, data TEXT NOT NULL, updated REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS nodes(node_id TEXT NOT NULL,gateway_id TEXT NOT NULL,data TEXT NOT NULL,updated REAL NOT NULL,PRIMARY KEY(node_id,gateway_id));
    CREATE TABLE IF NOT EXISTS channels(channel_id TEXT NOT NULL,gateway_id TEXT NOT NULL,data TEXT NOT NULL,updated REAL NOT NULL,PRIMARY KEY(channel_id,gateway_id));
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT,event_id TEXT UNIQUE NOT NULL,gateway_id TEXT NOT NULL,data TEXT NOT NULL,observed REAL NOT NULL);
    CREATE INDEX IF NOT EXISTS events_observed ON events(observed);
    CREATE TABLE IF NOT EXISTS outbox(message_id TEXT PRIMARY KEY,client_nonce TEXT UNIQUE,gateway_id TEXT NOT NULL,destination_id TEXT NOT NULL,channel_id TEXT NOT NULL,payload TEXT NOT NULL,status TEXT NOT NULL,created REAL NOT NULL,expires REAL NOT NULL,receipt TEXT);\n    CREATE TABLE IF NOT EXISTS routes(destination_id TEXT NOT NULL,next_hop_id TEXT NOT NULL,transport TEXT NOT NULL,successes INTEGER NOT NULL DEFAULT 0,failures INTEGER NOT NULL DEFAULT 0,last_observed REAL NOT NULL,latency_ms INTEGER NOT NULL DEFAULT 0,hops INTEGER NOT NULL DEFAULT 0,rssi_dbm INTEGER,snr_db REAL,revoked INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(destination_id,next_hop_id,transport));
    CREATE TABLE IF NOT EXISTS spectrum_observations(id INTEGER PRIMARY KEY AUTOINCREMENT,gateway_id TEXT NOT NULL,data TEXT NOT NULL,observed REAL NOT NULL);
    """)
    return c
def clean_event(e,gid):
    allowed={"event_id","transport","gateway_id","node_id","destination_id","channel_id","channel_label","preset","direction","observed_at","payload_bytes","delivery_state","rssi_dbm","snr_db","hop_count","message_kind","privacy_class","payload_preview","region_id","tile_x","tile_y","child_index","grid_profile_version","rtile"}
    x={k:v for k,v in e.items() if k in allowed}
    x["gateway_id"]=gid
    x["privacy_class"]=x.get("privacy_class","redacted")
    if x["privacy_class"] not in ("public","community","private","redacted"):raise ValueError("invalid privacy_class")
    if x["privacy_class"] in ("private","redacted"):x["payload_preview"]=None
    if x.get("payload_preview") is not None and len(str(x["payload_preview"]))>180:raise ValueError("payload_preview exceeds 180 characters")
    x.setdefault("payload_bytes",0);x.setdefault("delivery_state","observed")
    x["payload_bytes"]=int(x["payload_bytes"])
    if x["payload_bytes"]<0 or x["payload_bytes"]>65535:raise ValueError("payload_bytes out of range")
    if x.get("rtile") is not None:x["rtile"]=normalize_node_location(x["rtile"])
    elif "tile_x" in x or "tile_y" in x:
        x["rtile"]=normalize_node_location({"region_id":x.get("region_id"),"profile_version":x.get("grid_profile_version",1),"x":x.get("tile_x"),"y":x.get("tile_y"),"child_index":x.get("child_index")})
    if not x.get("event_id"):raise ValueError("event_id required")
    if not x.get("node_id") or not x.get("channel_id") or not x.get("transport"):raise ValueError("transport, node_id and channel_id required")
    return x

def supervisor_authorizations():
    base=os.environ.get("PHONECIAN_SUPERVISOR_URL","").rstrip("/")
    token=os.environ.get("PHONECIAN_SUPERVISOR_RLINK_READ_TOKEN","")
    if not base or not token:return {"status":"not_configured","nodes":[],"node_count":0,"identity_verified":False,"radio_privileges_enabled":False}
    if not (base.startswith("https://") or base.startswith("http://127.0.0.1") or base.startswith("http://localhost")):
        return {"status":"unavailable","nodes":[],"node_count":0,"identity_verified":False,"radio_privileges_enabled":False,"error":"HTTPS required"}
    req=urllib.request.Request(base+"/v1/supervisor/rlink-authorizations",headers={"Authorization":"Bearer "+token,"Accept":"application/json"},method="GET")
    try:
        with urllib.request.urlopen(req,timeout=3) as response:
            data=json.loads(response.read(128*1024))
        if data.get("schema")!="phonecian-rlink-authorization-view/1" or not isinstance(data.get("nodes"),list):
            raise ValueError("unexpected Supervisor response")
        return {"status":"connected","nodes":data["nodes"],"node_count":len(data["nodes"]),"generated_at":data.get("generated_at"),"identity_verified":False,"radio_privileges_enabled":False}
    except Exception:
        return {"status":"unavailable","nodes":[],"node_count":0,"identity_verified":False,"radio_privileges_enabled":False,"error":"Supervisor authorization view unavailable"}

def attach_supervisor_leases(nodes,view):
    by_id={}
    for item in view.get("nodes",[]) if view.get("status")=="connected" else []:
        node_id=item.get("telemetry_node_id")
        leases=item.get("active_leases") or []
        if isinstance(node_id,str) and node_id and leases:
            by_id[node_id]=item
    for node in nodes:
        item=by_id.get(str(node.get("node_id","")))
        leases=item.get("active_leases",[]) if item else []
        node["supervisor_lease_active"]=bool(leases)
        if item:
            node["supervisor_worker_id"]=item.get("worker_id")
            node["supervisor_scopes"]=sorted({str(x.get("scope")) for x in leases if x.get("scope")})
            node["supervisor_lease_expires_at"]=max((str(x.get("expires_at","")) for x in leases),default="")
        # A Supervisor worker lease is not radio authorization or node identity proof.
        node["authorized"]=False
    return nodes

class Handler(BaseHTTPRequestHandler):
    server_version="RLinkCollector/1"
    def log_message(self,fmt,*args):print("%s - %s"%(self.address_string(),fmt%args),flush=True)
    def send_json(self,code,obj):
        b=json.dumps(obj,separators=(",",":")).encode();self.send_response(code);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(b)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(b)
    def body(self):
        n=int(self.headers.get("Content-Length","0"))
        if n<0 or n>MAX_BODY:raise ValueError("body limit exceeded")
        return json.loads(self.rfile.read(n) or b"{}")
    def gateway_auth(self,gid):return auth(self,token_map().get(gid,""))
    def do_GET(self):
        p=urlparse(self.path);path=p.path
        if path=="/health":return self.send_json(200,{"ok":True,"service":"rlink-collector"})
        if path=="/":
            target=Path(__file__).resolve().parent/"www"/"index.html"
            if not target.exists():return self.send_json(404,{"error":"dashboard asset missing"})
            b=target.read_bytes();self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.send_header("Content-Length",str(len(b)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(b);return
        if path=="/api/v1/snapshot":return self.snapshot()
        if path=="/api/v1/events":
            if not auth(self,os.environ.get("RLINK_ROOM_TOKEN_SHA256","")):return self.send_json(401,{"error":"private room authorization required"})
            return self.sse()
        if path=="/api/v1/gateways":return self.list_table("gateways")
        if path=="/api/v1/nodes":return self.list_table("nodes")
        if path=="/api/v1/channels":return self.list_table("channels")
        parts=path.strip("/").split("/")
        if len(parts)==5 and parts[:3]==["api","v1","gateways"] and parts[4]=="outbox":
            gid=unquote(parts[3])
            if not self.gateway_auth(gid):return self.send_json(401,{"error":"gateway authentication required"})
            if not PRIVILEGED_RADIO_OPERATIONS_ENABLED:return self.send_json(403,{"error":"privileged radio operations disabled by release gate"})
            c=db();rows=c.execute("SELECT * FROM outbox WHERE gateway_id=? AND status='queued' AND expires>? ORDER BY created LIMIT 64",(gid,time.time())).fetchall()
            return self.send_json(200,{"messages":[dict(message_id=r["message_id"],destination_id=r["destination_id"],channel_id=r["channel_id"],payload=r["payload"],expires_at=r["expires"]) for r in rows]})
        return self.send_json(404,{"error":"not found"})
    def list_table(self,table):
        if not auth(self,os.environ.get("RLINK_ROOM_TOKEN_SHA256","")):return self.send_json(401,{"error":"private room authorization required"})
        c=db()
        if table=="gateways":rows=c.execute("SELECT data FROM gateways").fetchall()
        elif table=="nodes":rows=c.execute("SELECT data FROM nodes").fetchall()
        else:rows=c.execute("SELECT data FROM channels").fetchall()
        items=[json.loads(r["data"]) for r in rows]
        if table=="nodes":items=[public_record(x) for x in items]
        return self.send_json(200,{"items":items})
    def snapshot(self):
        now=time.time();c=db()
        if not auth(self,os.environ.get("RLINK_ROOM_TOKEN_SHA256","")):
            gateways=[json.loads(r["data"]) for r in c.execute("SELECT data FROM gateways")]
            online=sum(1 for g in gateways if now-float(g.get("updated_epoch",now))<90)
            nodes=c.execute("SELECT COUNT(DISTINCT node_id) AS n FROM nodes").fetchone()["n"]
            def public_totals(window):
                row=c.execute("SELECT COUNT(*) n,COALESCE(SUM(json_extract(data,'$.payload_bytes')),0) b FROM events WHERE observed>=?",(now-window,)).fetchone()
                return {"messages":row["n"],"bytes":row["b"]}
            return self.send_json(200,{"schema":"rlink-public-summary/1","generated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(now)),"gateway_count":len(gateways),"online_gateway_count":online,"observed_node_count":nodes,"traffic_1m":public_totals(60),"traffic_5m":public_totals(300),"traffic_60m":public_totals(3600),"privacy":"aggregate-only"})
        gateways=[json.loads(r["data"]) for r in c.execute("SELECT data FROM gateways")]
        nodes_raw=[json.loads(r["data"]) for r in c.execute("SELECT data FROM nodes")]
        supervisor_view=supervisor_authorizations();attach_supervisor_leases(nodes_raw,supervisor_view)
        events_raw=[json.loads(r["data"]) for r in c.execute("SELECT data FROM events ORDER BY observed DESC LIMIT 100")]
        nodes=[public_record(x) for x in nodes_raw]
        events=[public_record(x) for x in events_raw]
        def totals(window):
            row=c.execute("SELECT COUNT(*) n,COALESCE(SUM(json_extract(data,'$.payload_bytes')),0) b FROM events WHERE observed>=?",(now-window,)).fetchone()
            return {"messages":row["n"],"bytes":row["b"]}
        channels={}
        presets={}
        for row in c.execute("SELECT data FROM channels"):
            ch=json.loads(row["data"]);key=(ch.get("transport","unknown"),str(ch["channel_id"]),ch.get("preset",""))
            channels.setdefault(key,{"transport":key[0],"channel_id":key[1],"channel_label":ch.get("channel_label",key[1]),"preset":key[2],"messages_1m":0,"bytes_1m":0,"gateway_id":ch.get("gateway_id"),"send_enabled":bool(ch.get("send_enabled",False))})
        for r in c.execute("SELECT data,observed FROM events WHERE observed>=?",(now-60,)):
            e=json.loads(r["data"]);key=(e["transport"],e["channel_id"],e.get("preset",""))
            a=channels.setdefault(key,{"transport":key[0],"channel_id":key[1],"channel_label":e.get("channel_label",key[1]),"preset":key[2],"messages_1m":0,"bytes_1m":0})
            a["messages_1m"]+=1;a["bytes_1m"]+=int(e.get("payload_bytes",0))
            pk=(key[0],key[2]);q=presets.setdefault(pk,{"transport":pk[0],"preset":pk[1],"messages_1m":0,"bytes_1m":0});q["messages_1m"]+=1;q["bytes_1m"]+=int(e.get("payload_bytes",0))
        routes=[dict(destination_id=r["destination_id"],next_hop_id=r["next_hop_id"],transport=r["transport"],successes=r["successes"],failures=r["failures"],loss_ppm=int(r["failures"]*1000000/max(1,r["successes"]+r["failures"])),last_observed_at=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(r["last_observed"])),latency_ms=r["latency_ms"],hops=r["hops"],rssi_dbm=r["rssi_dbm"],snr_db=r["snr_db"]) for r in c.execute("SELECT * FROM routes WHERE revoked=0 AND last_observed>? ORDER BY last_observed DESC LIMIT 200",(now-120,))]
        spectrum=[json.loads(r["data"]) for r in c.execute("SELECT data FROM spectrum_observations WHERE observed>? ORDER BY observed DESC LIMIT 100",(now-3600,))]
        for g in gateways:
            g["online"]=now-float(g.get("updated_epoch",now))<90
        return self.send_json(200,{"generated_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(now)),"gateways":gateways,"nodes":nodes,"channels":sorted(channels.values(),key=lambda x:(-x["messages_1m"],-x["bytes_1m"],x["channel_id"])),"presets":sorted(presets.values(),key=lambda x:(-x["messages_1m"],-x["bytes_1m"])),"traffic_1m":totals(60),"traffic_5m":totals(300),"traffic_60m":totals(3600),"recent_events":events,"routes":routes,"regional_capacity":capacity_summary(nodes_raw,events_raw),"supervisor_authorization":{k:v for k,v in supervisor_view.items() if k!="nodes"},"spectrum_observations":spectrum})
    def sse(self):
        self.send_response(200);self.send_header("Content-Type","text/event-stream");self.send_header("Cache-Control","no-cache");self.send_header("Connection","keep-alive");self.end_headers()
        last=sse_resume_cursor(self.path,self.headers.get("Last-Event-ID"))
        try:
            deadline=time.time()+25
            while time.time()<deadline:
                c=db();rows=c.execute("SELECT id,data FROM events WHERE id>? ORDER BY id LIMIT 100",(last,)).fetchall()
                for r in rows:
                    last=r["id"];payload=json.dumps({"type":"traffic","event":public_record(json.loads(r["data"]))},separators=(",",":"))
                    self.wfile.write(("id: %d\ndata: %s\n\n"%(last,payload)).encode());self.wfile.flush()
                if not rows:self.wfile.write(b": keepalive\n\n");self.wfile.flush()
                time.sleep(1)
        except (BrokenPipeError,ConnectionResetError):pass
    def do_POST(self):
        p=urlparse(self.path);parts=p.path.strip("/").split("/")
        try:data=self.body()
        except Exception as e:return self.send_json(400,{"error":str(e)})
        if p.path=="/api/v1/messages":return self.submit_message(data)
        if len(parts)==5 and parts[:3]==["api","v1","gateways"] and parts[4]=="events":
            gid=unquote(parts[3])
            if not self.gateway_auth(gid):return self.send_json(401,{"error":"gateway authentication required"})
            return self.ingest(gid,data)
        if len(parts)==5 and parts[:3]==["api","v1","gateways"] and parts[4]=="routes-revoke":
            gid=unquote(parts[3])
            if not self.gateway_auth(gid):return self.send_json(401,{"error":"gateway authentication required"})
            c=db();c.execute("UPDATE routes SET revoked=1 WHERE destination_id=? AND next_hop_id=? AND transport=?",(str(data.get("destination_id","")),str(data.get("next_hop_id","")),str(data.get("transport",""))));c.commit()
            return self.send_json(202,{"revoked":True})
        if len(parts)==5 and parts[:3]==["api","v1","gateways"] and parts[4]=="receipts":
            gid=unquote(parts[3])
            if not self.gateway_auth(gid):return self.send_json(401,{"error":"gateway authentication required"})
            return self.receipts(gid,data)
        if len(parts)==5 and parts[:3]==["api","v1","channels"] and parts[4]=="join":
            channel=unquote(parts[3]);c=db()
            if not c.execute("SELECT 1 FROM channels WHERE channel_id=? LIMIT 1",(channel,)).fetchone():return self.send_json(404,{"error":"channel not found"})
            return self.send_json(202,{"joined":True,"channel_id":channel,"note":"Subscription is local to this dashboard session; no RF transmission."})
        return self.send_json(404,{"error":"not found"})
    def ingest(self,gid,data):
        c=db();now=time.time();gateway=data.get("gateway",{"gateway_id":gid,"authorized":True})
        if gateway.get("gateway_id")!=gid:return self.send_json(400,{"error":"gateway_id mismatch"})
        gateway["gateway_id"]=gid;gateway["authorized"]=True;gateway["updated_epoch"]=now
        gateway["reported_send_enabled"]=bool(gateway.get("send_enabled",False));gateway["send_enabled"]=False
        gateway.setdefault("endpoint_id",gid);gateway["last_seen"]=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(now))
        gateway.setdefault("overlay","local");gateway.setdefault("receive_enabled",True);gateway.setdefault("capabilities",["receive"])
        if gateway.get("transport") not in ("meshtastic","meshcore","reticulum-rnode","ham-kiss"):return self.send_json(400,{"error":"gateway transport must be explicitly declared"})
        c.execute("INSERT OR REPLACE INTO gateways VALUES(?,?,?)",(gid,json.dumps(gateway),now))
        for n in data.get("nodes",[]):
            n["gateway_id"]=gid;n["transport"]=gateway.get("transport","unknown");n["overlay"]=gateway.get("overlay","local");n["gateway_label"]=gateway.get("label",gid);n["locality"]=gateway.get("locality","")
            # Gateway-reported observations never confer enrollment or authority.
            n["discovery_state"]="observed";n["enrolled"]=False;n["qualified"]=False;n["authorized"]=False
            n["reported_send_enabled"]=bool(n.get("send_enabled",False));n["send_enabled"]=False
            if n.get("rtile") is not None:n["rtile"]=normalize_node_location(n["rtile"])
            elif n.get("tile_x") is not None and n.get("tile_y") is not None:
                n["rtile"]=normalize_node_location({"region_id":n.get("region_id"),"profile_version":n.get("grid_profile_version",1),"x":n["tile_x"],"y":n["tile_y"],"child_index":n.get("child_index")})
            c.execute("INSERT OR REPLACE INTO nodes VALUES(?,?,?,?)",(str(n["node_id"]),gid,json.dumps(n),now))
        for ch in data.get("channels",[]):
            ch["gateway_id"]=gid;ch["transport"]=gateway.get("transport",ch.get("transport","unknown"))
            ch["reported_send_enabled"]=bool(ch.get("send_enabled",False));ch["send_enabled"]=False
            c.execute("INSERT OR REPLACE INTO channels VALUES(?,?,?,?)",(str(ch["channel_id"]),gid,json.dumps(ch),now))
        inserted=0
        try:
            for raw in data.get("events",[]):
                e=clean_event(raw,gid);c.execute("INSERT OR IGNORE INTO events(event_id,gateway_id,data,observed) VALUES(?,?,?,?)",(e["event_id"],gid,json.dumps(e),now));inserted+=c.execute("SELECT changes()").fetchone()[0]
        except Exception as e:c.rollback();return self.send_json(400,{"error":str(e)})
        for raw in data.get("observations",[]):
            o={k:raw.get(k) for k in ("transport","channel_id","channel_label","preset","observed_at","rssi_dbm","snr_db","airtime_us","source","confidence_permille")}
            if not o.get("transport") or not o.get("channel_id") or not o.get("source") or not o.get("observed_at"):c.rollback();return self.send_json(400,{"error":"observation requires transport, channel_id, source and observed_at"})
            if int(o.get("confidence_permille") or 0)<0 or int(o.get("confidence_permille") or 0)>1000:c.rollback();return self.send_json(400,{"error":"confidence_permille out of range"})
            if int(o.get("airtime_us") or 0)<0:c.rollback();return self.send_json(400,{"error":"airtime_us must be non-negative"})
            o["gateway_id"]=gid
            c.execute("INSERT INTO spectrum_observations(gateway_id,data,observed) VALUES(?,?,?)",(gid,json.dumps(o),now))
        c.commit();return self.send_json(202,{"accepted":inserted,"observations":len(data.get("observations",[])),"gateway_id":gid})
    def submit_message(self,d):
        expected=os.environ.get("RLINK_ROOM_TOKEN_SHA256","")
        if not auth(self,expected):return self.send_json(401,{"error":"room session authentication required"})
        if not PRIVILEGED_RADIO_OPERATIONS_ENABLED:return self.send_json(403,{"error":"privileged radio operations disabled by release gate"})
        gid=str(d.get("gateway_id",""));dest=str(d.get("destination_id",""));channel=str(d.get("channel_id",""));payload=str(d.get("payload",""))
        if not all([gid,dest,channel,payload]) or len(payload.encode())>180:return self.send_json(400,{"error":"gateway, destination, channel and <=180-byte payload required"})
        c=db()
        n=c.execute("SELECT data FROM nodes WHERE gateway_id=? AND node_id=?",(gid,dest)).fetchone()
        gateway_row=c.execute("SELECT data FROM gateways WHERE gateway_id=?",(gid,)).fetchone()
        chrow=c.execute("SELECT data FROM channels WHERE gateway_id=? AND channel_id=?",(gid,channel)).fetchone()
        if not gateway_row or not chrow:return self.send_json(404,{"error":"authorized gateway or channel not found"})
        gateway=json.loads(gateway_row["data"]);channel_data=json.loads(chrow["data"])
        if not gateway.get("authorized") or not gateway.get("send_enabled") or not channel_data.get("send_enabled"):return self.send_json(403,{"error":"gateway/channel is receive-only or not authorized"})
        if dest=="@channel":
            if gateway.get("transport") not in ("meshtastic","meshcore"):return self.send_json(403,{"error":"channel broadcast is unsupported on this transport"})
        else:
            if not n:return self.send_json(404,{"error":"authorized destination node not found"})
            node=json.loads(n["data"])
            if not node.get("send_enabled"):return self.send_json(403,{"error":"destination node is receive-only"})
        nonce=str(d.get("client_nonce",""));mid="rlm-"+hashlib.sha256((gid+dest+channel+nonce+str(time.time_ns())).encode()).hexdigest()[:24]
        expires=min(float(d.get("expires_at_epoch",time.time()+120)),time.time()+300)
        try:c.execute("INSERT INTO outbox VALUES(?,?,?,?,?,?,?,?,?,NULL)",(mid,nonce or None,gid,dest,channel,payload,"queued",time.time(),expires));c.commit()
        except sqlite3.IntegrityError:
            row=c.execute("SELECT message_id,status FROM outbox WHERE client_nonce=?",(nonce,)).fetchone();return self.send_json(202,{"message_id":row["message_id"],"state":row["status"]})
        return self.send_json(202,{"message_id":mid,"state":"queued","note":"Gateway must re-authorize and submit through its native stack."})
    def receipts(self,gid,d):
        c=db();mid=str(d.get("message_id",""));status=str(d.get("status",""))
        if status not in ("custody","delivered","failed","expired","rejected"):return self.send_json(400,{"error":"invalid receipt status"})
        row=c.execute("SELECT message_id FROM outbox WHERE message_id=? AND gateway_id=?",(mid,gid)).fetchone()
        if not row:return self.send_json(404,{"error":"message not found"})
        c.execute("UPDATE outbox SET status=?,receipt=? WHERE message_id=?",(status,json.dumps(d),mid))
        ro=d.get("route_observation")
        if ro and status in ("delivered","failed"):
            dest=str(ro.get("destination_id", ""));nxt=str(ro.get("next_hop_id", ""));transport=str(ro.get("transport", ""))
            if dest and nxt and transport:
                success=1 if status=="delivered" else 0;failure=1 if status=="failed" else 0
                c.execute("""INSERT INTO routes(destination_id,next_hop_id,transport,successes,failures,last_observed,latency_ms,hops,rssi_dbm,snr_db)
                VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(destination_id,next_hop_id,transport) DO UPDATE SET
                successes=successes+excluded.successes,failures=failures+excluded.failures,last_observed=excluded.last_observed,
                latency_ms=CASE WHEN excluded.latency_ms>0 THEN (latency_ms*3+excluded.latency_ms)/4 ELSE latency_ms END,
                hops=CASE WHEN excluded.hops>0 THEN excluded.hops ELSE hops END,
                rssi_dbm=COALESCE(excluded.rssi_dbm,rssi_dbm),snr_db=COALESCE(excluded.snr_db,snr_db)""",
                (dest,nxt,transport,success,failure,time.time(),int(ro.get("latency_ms",0)),int(ro.get("hops",0)),ro.get("rssi_dbm"),ro.get("snr_db")))
        c.commit()
        return self.send_json(202,{"message_id":mid,"state":status})
if __name__=="__main__":
    print("R-LINK collector listening on %s:%d"%(BIND,PORT),flush=True)
    ThreadingHTTPServer((BIND,PORT),Handler).serve_forever()
