"""R-LINK v0.3 collector extension: registry, route selection and intelligence."""
import json, os, time
from urllib.parse import urlparse, parse_qs, unquote
import collector
from adapter_contract import validate_manifest, ContractError
from traffic_intelligence import summarize, route_score

_base_db=collector.db
def db():
    c=_base_db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS adapter_registry(adapter_id TEXT PRIMARY KEY,gateway_id TEXT NOT NULL UNIQUE,manifest TEXT NOT NULL,manifest_sha256 TEXT NOT NULL,registered_at REAL NOT NULL,last_seen REAL NOT NULL,active INTEGER NOT NULL DEFAULT 1);
    CREATE TABLE IF NOT EXISTS route_decisions(id INTEGER PRIMARY KEY AUTOINCREMENT,message_id TEXT NOT NULL,destination_id TEXT NOT NULL,requested_gateway TEXT NOT NULL,selected_gateway TEXT NOT NULL,transport TEXT NOT NULL,score REAL NOT NULL,reason TEXT NOT NULL,created REAL NOT NULL);
    CREATE INDEX IF NOT EXISTS route_decisions_created ON route_decisions(created);
    """)
    return c
collector.db=db
_base_get=collector.Handler.do_GET
_base_post=collector.Handler.do_POST
_base_ingest=collector.Handler.ingest
_base_submit=collector.Handler.submit_message

def _operator(self):
    return collector.auth(self,os.environ.get("RLINK_ROOM_TOKEN_SHA256",""))

def _register(self,data):
    if not _operator(self):return self.send_json(401,{"error":"operator authorization required"})
    try:m=validate_manifest(data.get("manifest"))
    except (ContractError,AttributeError,TypeError) as e:return self.send_json(400,{"error":str(e)})
    c=db();old=c.execute("SELECT manifest_sha256 FROM adapter_registry WHERE adapter_id=? OR gateway_id=?",(m["adapter_id"],m["gateway_id"])).fetchone()
    if old and old["manifest_sha256"]!=m["manifest_sha256"]:return self.send_json(409,{"error":"adapter or gateway identity already registered with a different manifest; revoke before replacing"})
    now=time.time()
    c.execute("INSERT INTO adapter_registry(adapter_id,gateway_id,manifest,manifest_sha256,registered_at,last_seen,active) VALUES(?,?,?,?,?,?,1) ON CONFLICT(adapter_id) DO UPDATE SET manifest=excluded.manifest,manifest_sha256=excluded.manifest_sha256,last_seen=excluded.last_seen,active=1",(m["adapter_id"],m["gateway_id"],json.dumps(m),m["manifest_sha256"],now,now));c.commit()
    return self.send_json(201,{"registered":True,"adapter_id":m["adapter_id"],"gateway_id":m["gateway_id"],"manifest_sha256":m["manifest_sha256"],"capabilities":m["capabilities"]})

def do_POST(self):
    path=urlparse(self.path).path;parts=path.strip("/").split("/")
    if path=="/api/v1/adapters/register":
        try:d=self.body()
        except Exception as e:return self.send_json(400,{"error":str(e)})
        return _register(self,d)
    if len(parts)==5 and parts[:3]==["api","v1","adapters"] and parts[4]=="revoke":
        if not _operator(self):return self.send_json(401,{"error":"operator authorization required"})
        aid=unquote(parts[3]);c=db();cur=c.execute("UPDATE adapter_registry SET active=0 WHERE adapter_id=?",(aid,));c.commit()
        return self.send_json(200 if cur.rowcount else 404,{"revoked":bool(cur.rowcount),"adapter_id":aid})
    return _base_post(self)

def do_GET(self):
    path=urlparse(self.path).path
    if path=="/api/v1/adapters":
        if not _operator(self):return self.send_json(401,{"error":"operator authorization required"})
        c=db();rows=c.execute("SELECT manifest,registered_at,last_seen,active FROM adapter_registry ORDER BY adapter_id").fetchall()
        return self.send_json(200,{"items":[{"manifest":json.loads(r["manifest"]),"registered_at":r["registered_at"],"last_seen":r["last_seen"],"active":bool(r["active"])} for r in rows]})
    if path=="/api/v1/traffic/intelligence":
        if not _operator(self):return self.send_json(401,{"error":"operator authorization required"})
        c=db();events=[json.loads(r["data"]) for r in c.execute("SELECT data FROM events WHERE observed>? ORDER BY observed DESC LIMIT 2000",(time.time()-3600,))]
        obs=[json.loads(r["data"]) for r in c.execute("SELECT data FROM spectrum_observations WHERE observed>? ORDER BY observed DESC LIMIT 500",(time.time()-3600,))]
        routes=[dict(r) for r in c.execute("SELECT * FROM routes WHERE revoked=0 ORDER BY last_observed DESC LIMIT 500")]
        return self.send_json(200,summarize(events,obs,routes))
    if path=="/api/v1/routes/decisions":
        if not _operator(self):return self.send_json(401,{"error":"operator authorization required"})
        c=db();rows=c.execute("SELECT * FROM route_decisions ORDER BY id DESC LIMIT 100").fetchall()
        return self.send_json(200,{"items":[dict(r) for r in rows]})
    return _base_get(self)

def ingest(self,gid,data):
    gateway=data.get("gateway",{}) if isinstance(data,dict) else {}
    aid=gateway.get("adapter_id")
    if aid:
        c=db();row=c.execute("SELECT gateway_id,active,manifest FROM adapter_registry WHERE adapter_id=?",(aid,)).fetchone()
        if not row or not row["active"] or row["gateway_id"]!=gid:return self.send_json(403,{"error":"adapter is not registered and active for this gateway"})
        manifest=json.loads(row["manifest"])
        if gateway.get("transport")!=manifest["transport"]:return self.send_json(400,{"error":"gateway transport differs from registered adapter"})
        c.execute("UPDATE adapter_registry SET last_seen=? WHERE adapter_id=?",(time.time(),aid));c.commit()
    return _base_ingest(self,gid,data)

def submit_message(self,d):
    # Preserve the existing authentication and validation path; choose a gateway
    # only after validating the operator's room credential.
    if not _operator(self):return _base_submit(self,d)
    requested=str(d.get("gateway_id",""));dest=str(d.get("destination_id",""));channel=str(d.get("channel_id",""))
    if dest=="@channel":return _base_submit(self,d)
    c=db();source=c.execute("SELECT data FROM gateways WHERE gateway_id=?",(requested,)).fetchone()
    source_data=json.loads(source["data"]) if source else {}
    candidates=[]
    rows=c.execute("""SELECT n.gateway_id,n.data AS node_data,ch.data AS channel_data,g.data AS gateway_data
      FROM nodes n JOIN channels ch ON ch.gateway_id=n.gateway_id AND json_extract(ch.data,'$.channel_id')=?
      JOIN gateways g ON g.gateway_id=n.gateway_id
      WHERE n.node_id=?""",(channel,dest)).fetchall()
    for row in rows:
        node=json.loads(row["node_data"]);ch=json.loads(row["channel_data"]);gw=json.loads(row["gateway_data"]);transport=gw.get("transport","")
        if not node.get("send_enabled") or not ch.get("send_enabled") or not gw.get("authorized") or not gw.get("send_enabled"):continue
        # Cross-transport bridging is opt-in, and ham/KISS is never bridged.
        if transport=="ham-kiss" or source_data.get("transport")=="ham-kiss":
            if transport!=source_data.get("transport"):continue
        elif source_data.get("transport") and transport!=source_data.get("transport") and os.environ.get("RLINK_ALLOW_CROSS_TRANSPORT","0")!="1":continue
        route=c.execute("SELECT * FROM routes WHERE destination_id=? AND next_hop_id=? AND transport=? AND revoked=0 ORDER BY last_observed DESC LIMIT 1",(dest,row["gateway_id"],transport)).fetchone()
        if route:
            age=max(0,time.time()-route["last_observed"]);score=route_score(route["successes"],route["failures"],route["latency_ms"],route["hops"],age);reason="observed-route"
        else:score=0.5;reason="direct-inventory-no-route-history"
        if row["gateway_id"]==requested:score=min(1.0,score+0.02);reason+="+local-preference"
        candidates.append((score,row["gateway_id"],transport,reason))
    if candidates:
        candidates.sort(key=lambda x:(-x[0],x[1]));score,selected,transport,reason=candidates[0]
        d=dict(d);d["gateway_id"]=selected
        # Let the original submitter create the idempotent outbox item, then
        # attach the deterministic route decision to its message ID.
        class Capture:
            pass
        before=c.execute("SELECT message_id FROM outbox WHERE client_nonce=?",(str(d.get("client_nonce","")),)).fetchone()
        result_holder={}
        original_send=self.send_json
        def capture(status,obj):
            result_holder.update(obj);return original_send(status,obj)
        self.send_json=capture
        try:response=_base_submit(self,d)
        finally:self.send_json=original_send
        mid=result_holder.get("message_id")
        if mid:
            c.execute("INSERT INTO route_decisions(message_id,destination_id,requested_gateway,selected_gateway,transport,score,reason,created) VALUES(?,?,?,?,?,?,?,?)",(mid,dest,requested,selected,transport,score,reason,time.time()));c.commit()
        return response
    return _base_submit(self,d)

collector.Handler.do_GET=do_GET
collector.Handler.do_POST=do_POST
collector.Handler.ingest=ingest
collector.Handler.submit_message=submit_message

if __name__=="__main__":
    print("R-LINK v0.3 collector listening on %s:%d"%(collector.BIND,collector.PORT),flush=True)
    collector.ThreadingHTTPServer((collector.BIND,collector.PORT),collector.Handler).serve_forever()
