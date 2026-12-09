"""Stdlib-only MCP Streamable HTTP client for an authorized Netdata MCP endpoint."""
from __future__ import annotations
import argparse, json, os, urllib.request, urllib.error
class MCPError(RuntimeError): pass
class MCPClient:
    def __init__(self, endpoint: str, token: str | None = None, timeout: int = 20):
        if not endpoint.startswith(("https://","http://")): raise ValueError("endpoint must be http(s)")
        self.endpoint,self.token,self.timeout=endpoint,token,timeout
        self.session_id=None; self.protocol_version="2025-03-26"; self._id=0
    def _post(self,payload,notification=False):
        headers={"Content-Type":"application/json","Accept":"application/json, text/event-stream",
                 "MCP-Protocol-Version":self.protocol_version}
        if self.token: headers["Authorization"]="Bearer "+self.token
        if self.session_id: headers["Mcp-Session-Id"]=self.session_id
        req=urllib.request.Request(self.endpoint,data=json.dumps(payload).encode(),headers=headers,method="POST")
        try:
            with urllib.request.urlopen(req,timeout=self.timeout) as resp:
                self.session_id=resp.headers.get("Mcp-Session-Id",self.session_id); body=resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail=exc.read().decode("utf-8","replace")[:1000]; raise MCPError(f"MCP HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc: raise MCPError(f"MCP connection failed: {exc}") from exc
        if notification or not body.strip(): return None
        if body.lstrip().startswith("{"): return json.loads(body)
        for line in body.splitlines():
            if line.startswith("data:"):
                data=line[5:].strip()
                if data and data!="[DONE]":
                    try: return json.loads(data)
                    except json.JSONDecodeError: pass
        raise MCPError("MCP response contained no JSON-RPC result")
    def request(self,method,params=None):
        self._id+=1; response=self._post({"jsonrpc":"2.0","id":self._id,"method":method,"params":params or {}})
        if not isinstance(response,dict): raise MCPError("missing JSON-RPC response")
        if "error" in response: raise MCPError(str(response["error"]))
        return response.get("result")
    def initialize(self):
        result=self.request("initialize",{"protocolVersion":self.protocol_version,"capabilities":{},
            "clientInfo":{"name":"rp13e-netdata-lab","version":"0.1.0"}})
        if isinstance(result,dict) and result.get("protocolVersion"):
            self.protocol_version=result["protocolVersion"]
        self._post({"jsonrpc":"2.0","method":"notifications/initialized"},notification=True)
        return result
    def list_tools(self): return self.request("tools/list")
    def call_tool(self,name,arguments): return self.request("tools/call",{"name":name,"arguments":arguments})
def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--endpoint",default=os.getenv("NETDATA_MCP_URL"))
    p.add_argument("--token",default=os.getenv("NETDATA_MCP_TOKEN")); p.add_argument("--call-tool")
    p.add_argument("--arguments",default="{}"); p.add_argument("--output")
    a=p.parse_args()
    if not a.endpoint: p.error("--endpoint or NETDATA_MCP_URL is required")
    c=MCPClient(a.endpoint,a.token); out={"initialize":c.initialize(),"tools":c.list_tools()}
    if a.call_tool:
        args=json.loads(a.arguments)
        if not isinstance(args,dict): p.error("--arguments must be a JSON object")
        out["tool_result"]=c.call_tool(a.call_tool,args)
    encoded=json.dumps(out,indent=2,sort_keys=True)
    if a.output:
        with open(a.output,"w",encoding="utf-8") as f: f.write(encoded+"\n")
    print(encoded)
if __name__=="__main__": main()
