import json,platform,statistics,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rp13e_srr import Definition,Instruction,OPERATORS,SRRRegistry,WorkingSetCache
N=100000
r=SRRRegistry([Definition(i,"sensor",f"s{i}",{}) for i in range(1,1025)])
b=Instruction(36,1,OPERATORS["gt"],30,2).encode();c=WorkingSetCache(r.get,64)
def run(fn):
 a=[]
 for _ in range(7):
  t=time.perf_counter_ns()
  for i in range(N):fn(i)
  a.append((time.perf_counter_ns()-t)/N)
 return {"median_ns":round(statistics.median(a),1),"min_ns":round(min(a),1)}
print(json.dumps({"python":platform.python_version(),"platform":platform.platform(),"iterations":N,"samples":7,"decode":run(lambda i:Instruction.decode(b)),"lookup":run(lambda i:r.get(i%1024+1)),"cache":run(lambda i:c.get(i%64+1)),"cache_stats":c.stats()},indent=2))
