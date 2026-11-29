"""Paired optimized-build CLI experiment, synthetic DB, no privileged operations."""
import sys,subprocess,tempfile,pathlib,time,statistics,json,hashlib
old,new=map(lambda p:str(pathlib.Path(p).resolve()),sys.argv[1:])
def run(exe,db,*args):
 p=subprocess.run([exe,db,*map(str,args)],capture_output=True,timeout=15)
 assert p.returncode==0,(args[0],p.stderr[:150])
 return p.stdout.decode().strip()
def measure(exe,db):
 run(exe,db,"init");run(exe,db,"put",0,1,"int","0");cap=run(exe,db,"admin-issue",1,3)
 g=1;times={k:[] for k in ("read","write_once","replay")}
 for _ in range(5):run(exe,db,"cap-read",cap,1)
 for i in range(100):
  if i%5==0:
   req=(hashlib.sha256(str(i).encode()).hexdigest(),g,1,"int",str(i),cap)
   t=time.perf_counter_ns();assert run(exe,db,"cap-put-once",*req)==f"COMMITTED|{g+1}";times["write_once"].append((time.perf_counter_ns()-t)/1e6);g+=1
   t=time.perf_counter_ns();assert run(exe,db,"cap-put-once",*req)==f"COMMITTED|{g}";times["replay"].append((time.perf_counter_ns()-t)/1e6)
  t=time.perf_counter_ns();assert run(exe,db,"cap-read",cap,1)=="int|"+str(i-i%5).encode().hex().upper();times["read"].append((time.perf_counter_ns()-t)/1e6)
 assert run(exe,db,"integrity")=="ok"
 return times
with tempfile.TemporaryDirectory() as d:
 db=d+"/compat";run(old,db,"init");run(old,db,"put",0,1,"int","0");cap=run(old,db,"admin-issue",1,3)
 req=("a"*64,1,1,"int","5",cap)
 assert run(old,db,"cap-put-once",*req)=="COMMITTED|2"
 assert run(new,db,"cap-read",cap,1)=="int|35" and run(new,db,"cap-put-once",*req)=="COMMITTED|2"
 req=("b"*64,2,1,"int","6",cap);assert run(new,db,"cap-put-once",*req)=="COMMITTED|3"
 assert run(old,db,"cap-put-once",*req)=="COMMITTED|3"
 print("PASS bidirectional old/new receipt and capability compatibility",flush=True)
 results={n:{k:[] for k in ("read","write_once","replay")} for n in ("old","new")}
 for r in range(4):
  order=[("old",old),("new",new)] if r%2==0 else [("new",new),("old",old)]
  for name,exe in order:
   t=measure(exe,d+f"/{r}-{name}")
   for k,v in t.items():results[name][k].extend(v)
   print(json.dumps({"round":r+1,"version":name,**{k:round(statistics.median(v),3) for k,v in t.items()}}),flush=True)
 for name,ops in results.items():
  for k,v in ops.items():print(json.dumps({"version":name,"operation":k,"n":len(v),"p50":round(statistics.median(v),3),"p95":round(statistics.quantiles(v,n=100,method="inclusive")[94],3)}),flush=True)
