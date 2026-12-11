"""Register a local R-LINK adapter manifest with an operator token from env."""
import argparse, json, os, urllib.request, urllib.error

def main():
    p=argparse.ArgumentParser()
    p.add_argument("manifest",help="path to adapter manifest JSON")
    p.add_argument("--collector",default=os.environ.get("RLINK_COLLECTOR_URL","http://127.0.0.1:8787"))
    a=p.parse_args()
    token=os.environ.get("RLINK_ROOM_TOKEN","")
    if len(token)<24:raise SystemExit("Set RLINK_ROOM_TOKEN locally (do not commit or paste it).")
    with open(a.manifest,encoding="utf-8") as f:manifest=json.load(f)
    body=json.dumps({"manifest":manifest}).encode()
    req=urllib.request.Request(a.collector.rstrip("/")+"/api/v1/adapters/register",data=body,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=10) as response:print(json.dumps(json.loads(response.read()),indent=2))
    except urllib.error.HTTPError as e:
        print(e.read().decode(errors="replace"));raise SystemExit(e.code)
if __name__=="__main__":main()
