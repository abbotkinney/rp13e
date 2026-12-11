"""R-LINK v0.3 collector extension: registry, route selection and intelligence."""
import json, math, os, time
from urllib.parse import urlparse, parse_qs, unquote
import collector
from adapter_contract import validate_manifest, ContractError
from traffic_intelligence import summarize, route_score

# This branch must not queue outbound radio actions before the security release gate.
PRIVILEGED_RADIO_OPERATIONS_ENABLED=False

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
    c=db();old=c.execute("SELECT adapter_id,gateway_id,manifest_sha256,active FROM adapter_registry WHERE adapter_id=? OR gateway_id=?",(m["adapter_id"],m["gateway_id"])).fetchone()
    now=time.time()
    if old:
        if old["adapter_id"]==m["adapter_id"] and old["gateway_id"]==m["gateway_id"] and old["manifest_sha256"]==m["manifest_sha256"]:
            c.execute("UPDATE adapter_registry SET active=1,last_seen=? WHERE adapter_id=?",(now,m["adapter_id"]));c.commit()
            return self.send_json(200,{"registered":True,"reactivated":not bool(old["active"]),"adapter_id":m["adapter_id"],"gateway_id":m["gateway_id"],"manifest_sha256":m["manifest_sha256"],"capabilities":m["capabilities"]})
        return self.send_json(409,{"error":"adapter_id or gateway_id already bound; use a new gateway identity or an audited migration"})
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
        c=db();row=c.execute("SELECT gateway_id,active,manifest,manifest_sha256 FROM adapter_registry WHERE adapter_id=?",(aid,)).fetchone()
        if not row or not row["active"] or row["gateway_id"]!=gid:return self.send_json(403,{"error":"adapter is not registered and active for this gateway"})
        manifest=json.loads(row["manifest"])
        if gateway.get("transport")!=manifest["transport"]:return self.send_json(400,{"error":"gateway transport differs from registered adapter"})
        if gateway.get("adapter_manifest_sha256")!=row["manifest_sha256"]:return self.send_json(403,{"error":"gateway manifest digest does not match active registration"})
        if gateway.get("send_enabled") and "send" not in manifest["capabilities"]:return self.send_json(403,{"error":"registered adapter does not permit send capability"})
        if manifest["transport"]=="ham-kiss" and (gateway.get("encrypted_payloads") is not False or gateway.get("automatic_cross_transport_forwarding") is not False):return self.send_json(403,{"error":"KISS gateway must explicitly disable encrypted payloads and cross-transport forwarding"})
        if any(isinstance(e,dict) and isinstance(e.get("payload_bytes"),int) and not isinstance(e.get("payload_bytes"),bool) and e["payload_bytes"]>manifest["max_payload_bytes"] for e in data.get("events",[])):return self.send_json(400,{"error":"event exceeds registered adapter payload limit"})
        c.execute("UPDATE adapter_registry SET last_seen=? WHERE adapter_id=?",(time.time(),aid));c.commit()
    return _base_ingest(self,gid,data)

def submit_message(self,d):
    if not _operator(self):return _base_submit(self,d)
    if not PRIVILEGED_RADIO_OPERATIONS_ENABLED:return self.send_json(403,{"error":"privileged radio operations disabled by release gate"})
    requested=str(d.get("gateway_id",""));dest=str(d.get("destination_id",""));channel=str(d.get("channel_id",""));payload=str(d.get("payload",""))
    nonce=str(d.get("client_nonce",""))
    if not all([requested,dest,channel,payload,nonce]) or any(len(x)>96 for x in (requested,dest,channel,nonce)) or len(payload.encode())>180:
        return self.send_json(400,{"error":"gateway, destination, channel, payload <=180 bytes and client_nonce required"})
    c=db()
    prior=c.execute("SELECT message_id,status,payload,gateway_id,destination_id,channel_id FROM outbox WHERE client_nonce=?",(nonce,)).fetchone()
    if prior:
        if (prior["payload"],prior["destination_id"],prior["channel_id"])!=(payload,dest,channel):return self.send_json(409,{"error":"client_nonce already used for a different request"})
        return self.send_json(202,{"message_id":prior["message_id"],"state":prior["status"],"idempotent_replay":True})
    source=c.execute("SELECT data FROM gateways WHERE gateway_id=?",(requested,)).fetchone()
    if not source:return _base_submit(self,d)
    source_data=json.loads(source["data"])
    candidates=[]
    # Direct destination inventory candidates.
    rows=c.execute("""SELECT n.gateway_id,n.data AS node_data,ch.data AS channel_data,g.data AS gateway_data
      FROM nodes n JOIN channels ch ON ch.gateway_id=n.gateway_id AND json_extract(ch.data,'$.channel_id')=?
      JOIN gateways g ON g.gateway_id=n.gateway_id WHERE n.node_id=?""",(channel,dest)).fetchall()
    for row in rows:
        node=json.loads(row["node_data"]);ch=json.loads(row["channel_data"]);gw=json.loads(row["gateway_data"]);transport=gw.get("transport","")
        if not node.get("send_enabled") or not ch.get("send_enabled") or not gw.get("authorized") or not gw.get("send_enabled"):continue
        if transport=="ham-kiss" or source_data.get("transport")=="ham-kiss":
            if transport!=source_data.get("transport") or row["gateway_id"]!=requested:continue
        elif source_data.get("transport") and transport!=source_data.get("transport") and os.environ.get("RLINK_ALLOW_CROSS_TRANSPORT","0")!="1":continue
        route=c.execute("SELECT * FROM routes WHERE destination_id=? AND next_hop_id=? AND transport=? AND revoked=0 ORDER BY last_observed DESC LIMIT 1",(dest,row["gateway_id"],transport)).fetchone()
        if route:
            age=max(0,time.time()-route["last_observed"]);score=route_score(route["successes"],route["failures"],route["latency_ms"],route["hops"],age);reason="observed-direct-route"
        else:score=0.5;reason="direct-inventory-no-route-history"
        if row["gateway_id"]==requested:score=min(1.0,score+0.02);reason+="+local-preference"
        candidates.append((score,row["gateway_id"],transport,reason))
    # Learned next-hop candidates allow a native gateway to forward toward a
    # destination it does not advertise locally. KISS never enters this path.
    if not candidates and source_data.get("transport")!="ham-kiss":
        learned=c.execute("""SELECT r.*,g.data AS gateway_data,ch.data AS channel_data
          FROM routes r JOIN gateways g ON g.gateway_id=r.next_hop_id
          JOIN channels ch ON ch.gateway_id=g.gateway_id AND json_extract(ch.data,'$.channel_id')=?
          WHERE r.destination_id=? AND r.revoked=0 AND r.last_observed>? ORDER BY r.last_observed DESC""",(channel,dest,time.time()-120)).fetchall()
        for row in learned:
            gw=json.loads(row["gateway_data"]);ch=json.loads(row["channel_data"]);transport=gw.get("transport","")
            if not gw.get("authorized") or not gw.get("send_enabled") or not ch.get("send_enabled"):continue
            if not gw.get("route_forwarding_enabled") and "route_forwarding" not in gw.get("capabilities",[]):continue
            if source_data.get("transport") and transport!=source_data.get("transport") and os.environ.get("RLINK_ALLOW_CROSS_TRANSPORT","0")!="1":continue
            if transport=="ham-kiss":continue
            age=max(0,time.time()-row["last_observed"]);score=route_score(row["successes"],row["failures"],row["latency_ms"],row["hops"],age)
            candidates.append((score,row["next_hop_id"],transport,"learned-next-hop"))
    if not candidates:return _base_submit(self,d)
    candidates.sort(key=lambda x:(-x[0],x[1]));score,selected,transport,reason=candidates[0]
    try:requested_expiry=float(d.get("expires_at_epoch",time.time()+120))
    except (TypeError,ValueError):return self.send_json(400,{"error":"invalid expires_at_epoch"})
    if not math.isfinite(requested_expiry):return self.send_json(400,{"error":"expires_at_epoch must be finite"})
    expires=min(requested_expiry,time.time()+300)
    if expires<=time.time():return self.send_json(410,{"error":"message already expired"})
    mid="rlm-"+__import__("hashlib").sha256((selected+dest+channel+nonce).encode()).hexdigest()[:24]
    try:
        c.execute("INSERT INTO outbox VALUES(?,?,?,?,?,?,?,?,?,NULL)",(mid,nonce,selected,dest,channel,payload,"queued",time.time(),expires))
        c.execute("INSERT INTO route_decisions(message_id,destination_id,requested_gateway,selected_gateway,transport,score,reason,created) VALUES(?,?,?,?,?,?,?,?)",(mid,dest,requested,selected,transport,score,reason,time.time()))
        c.commit()
    except Exception as e:
        c.rollback()
        prior=c.execute("SELECT message_id,status FROM outbox WHERE client_nonce=?",(nonce,)).fetchone()
        if prior:return self.send_json(202,{"message_id":prior["message_id"],"state":prior["status"],"idempotent_replay":True})
        return self.send_json(409,{"error":"route enqueue conflict: "+str(e)})
    return self.send_json(202,{"message_id":mid,"state":"queued","selected_gateway":selected,"route_score":score,"route_reason":reason,"note":"Gateway must re-authorize and submit through its native stack."})

collector.Handler.do_GET=do_GET
collector.Handler.do_POST=do_POST
collector.Handler.ingest=ingest
collector.Handler.submit_message=submit_message

if __name__=="__main__":
    print("R-LINK v0.3 collector listening on %s:%d"%(collector.BIND,collector.PORT),flush=True)
    collector.ThreadingHTTPServer((collector.BIND,collector.PORT),collector.Handler).serve_forever()
