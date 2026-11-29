"""Exploratory paired comparison of R4-007 and R4-008 CLI.
Separate synthetic DBs, fixed workloads, alternating order; not a kernel benchmark."""
import sys,subprocess,tempfile,pathlib,time,statistics,json
old,new=map(lambda p:str(pathlib.Path(p).resolve()),sys.argv[1:])
def measure(exe,db):
 def call(*a):
  p=subprocess.run([exe,db,*map(str,a)],capture_output=True,timeout=15)
  assert p.returncode==0,(a[0],p.stderr[:120])
  return p.stdout.decode().strip()
 call("init");call("put",0,1,"text","alpha")
 cap=call("admin-issue",1,3);g=1
 for _ in range(5):assert call("cap-read",cap,1)=="text|616C706861"
 times={"read":[],"write":[]}
 for i in range(100):
  if i%5==0:
   t=time.perf_counter_ns();call("cap-put",g,1,"text","alpha",cap);times["write"].append((time.perf_counter_ns()-t)/1e6);g+=1
  t=time.perf_counter_ns();assert call("cap-read",cap,1)=="text|616C706861";times["read"].append((time.perf_counter_ns()-t)/1e6)
 assert call("integrity")=="ok" and int(call("head").split("|")[0])==21
 return times
with tempfile.TemporaryDirectory() as d:
 results={"v3":{"read":[],"write":[]},"v4":{"read":[],"write":[]}}
 for r in range(4):
  order=[("v3",old),("v4",new)] if r%2==0 else [("v4",new),("v3",old)]
  for name,exe in order:
   t=measure(exe,d+f"/{r}-{name}")
   for k,v in t.items():results[name][k].extend(v)
   print(json.dumps({"round":r+1,"version":name,"read_p50":round(statistics.median(t["read"]),3),"write_p50":round(statistics.median(t["write"]),3)}),flush=True)
 for name,ops in results.items():
  for k,v in ops.items():
   print(json.dumps({"version":name,"op":k,"n":len(v),"p50":round(statistics.median(v),3),"p95":round(statistics.quantiles(v,n=100,method="inclusive")[94],3)}),flush=True)
