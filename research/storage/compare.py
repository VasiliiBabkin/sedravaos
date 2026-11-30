#!/usr/bin/env python3
"""SR-001/002/003 isolated storage model comparisons. Synthetic PUBLIC bytes only.
Not production kernel, no authority or receipt equivalence, no migration.
Each candidate uses SQLite DELETE/EXTRA, same value sequence, single writer.
Interval baseline is deliberately linear (no branching). Tree candidates retain roots.
"""
import argparse, hashlib, json, pathlib, random, sqlite3, statistics, subprocess, tempfile, time
P=argparse.ArgumentParser()
P.add_argument("--store",required=True);P.add_argument("--out",required=True)
P.add_argument("--sizes",default="128,1024,4096");P.add_argument("--edits",type=int,default=128)
P.add_argument("--rounds",type=int,default=3)
args=P.parse_args()
assert 1<=args.edits<=512 and 1<=args.rounds<=3
sizes=[int(x) for x in args.sizes.split(",")]
assert all(2<=n<=4096 and n&(n-1)==0 for n in sizes)
out=pathlib.Path(args.out);assert not out.exists();out.mkdir(mode=0o700)
def digest(b):return hashlib.sha256(b).digest()
def value(k,g):return ("object=%08d revision=%08d"%(k,g)).encode()
def workload(n):
 r=random.Random(58201+n);return [r.randrange(n) for _ in range(args.edits)]
def stats(ns):
 a=sorted(ns);return {"p50_ms":round(statistics.median(a)/1e6,4),"p95_ms":round(a[(95*len(a)+99)//100-1]/1e6,4)}
def timed(fn):
 t=time.perf_counter_ns();v=fn();return v,time.perf_counter_ns()-t
def open_db(path):
 c=sqlite3.connect(path)
 assert c.execute("PRAGMA journal_mode=DELETE").fetchone()==("delete",)
 c.execute("PRAGMA synchronous=EXTRA");assert c.execute("PRAGMA synchronous").fetchone()==(3,)
 return c
def bytes_db(p):return p.stat().st_size
def oracle(n,edits):
 states=[[value(k,0) for k in range(n)]]
 for g,k in enumerate(edits,1):
  a=states[-1].copy();a[k]=value(k,g);states.append(a)
 return states
def run_kernel(n,edits,base):
 p=base/"kernel.db"
 def call(*a):
  z=subprocess.run([args.store,str(p),*map(str,a)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
  return z.stdout.decode().strip()
 call("init");g=0
 for i in range(0,n,32):
  fields=[]
  for k in range(i,min(i+32,n)):fields.extend((k+1,"text",value(k,0).decode()))
  call("put",g,*fields);g+=1
 start_g=g;start=bytes_db(p)
 with sqlite3.connect(p) as c:
  first=c.execute("SELECT root FROM state").fetchone()[0]
  e0=c.execute("SELECT count(*) FROM entries").fetchone()[0]
 times=[];roots=[first]
 for ix,k in enumerate(edits,1):
  _,t=timed(lambda:call("put",g,k+1,"text",value(k,ix).decode()));g+=1;times.append(t)
  with sqlite3.connect(p) as c:roots.append(c.execute("SELECT root FROM state").fetchone()[0])
 states=oracle(n,edits);r=random.Random(901)
 for _ in range(96):
  g=r.randrange(len(roots));k=r.randrange(n);kind,h=call("read",roots[g],k+1).split("|")
  assert kind=="text" and bytes.fromhex(h)==states[g][k]
 with sqlite3.connect(p) as c:
  e=c.execute("SELECT count(*) FROM entries").fetchone()[0];v=c.execute("SELECT count(*) FROM versions").fetchone()[0]
  assert e-e0==n*len(edits) and v==n+len(edits)
  mode=c.execute("PRAGMA journal_mode").fetchone()[0]
 assert call("integrity")=="ok"
 return {"model":"actual_kernel_cli","n":n,"edits":len(edits),"initial_bytes":start,"final_bytes":bytes_db(p),"growth_bytes":bytes_db(p)-start,"new_map_rows":e-e0,"new_values":len(edits),"journal_mode_observed":mode,"write":stats(times),"historical_checks":96,"scope":"trusted put, no capability/receipt; process startup; production FULL, journal mode not changed"}
def run_model(model,n,edits,base,round_id):
 p=base/(model+".db");c=open_db(p)
 c.executescript("CREATE TABLE payload(id INTEGER PRIMARY KEY, body BLOB NOT NULL); CREATE TABLE roots(g INTEGER PRIMARY KEY, r BLOB);")
 # Same payload layout across all candidates. Unique versions, no payload dedup claim.
 c.executemany("INSERT INTO payload VALUES(?,?)",[(k+1,value(k,0)) for k in range(n)])
 if model=="copy":
  c.execute("CREATE TABLE mapping(g INTEGER,k INTEGER,v INTEGER,PRIMARY KEY(g,k)) WITHOUT ROWID")
  c.executemany("INSERT INTO mapping VALUES(0,?,?)",[(k,k+1) for k in range(n)])
 elif model=="interval":
  c.execute("CREATE TABLE mapping(k INTEGER,g INTEGER,v INTEGER,PRIMARY KEY(k,g)) WITHOUT ROWID")
  c.executemany("INSERT INTO mapping VALUES(?,0,?)",[(k,k+1) for k in range(n)])
 else:
  hashed=model=="merkle"
  c.execute("CREATE TABLE nodes(id "+("BLOB PRIMARY KEY" if hashed else "INTEGER PRIMARY KEY")+", a BLOB,b BLOB,v INTEGER)")
  def encode_id(x):
   if isinstance(x,int):return x.to_bytes(8,"big")
   return x
  def node(a=None,b=None,v=None):
   if hashed:
    raw=b"L"+v.to_bytes(8,"big") if v is not None else b"B"+a+b
    h=digest(raw);c.execute("INSERT OR IGNORE INTO nodes VALUES(?,?,?,?)",(h,a,b,v))
    assert c.execute("SELECT a,b,v FROM nodes WHERE id=?",(h,)).fetchone()==(a,b,v)
    return h
   return c.execute("INSERT INTO nodes(a,b,v) VALUES(?,?,?)",(a,b,v)).lastrowid
  def build(lo,hi):
   if hi-lo==1:return node(v=lo+1)
   m=(lo+hi)//2;return node(build(lo,m),build(m,hi))
  def get(x):
   row=c.execute("SELECT a,b,v FROM nodes WHERE id=?",(x,)).fetchone();assert row is not None
   if hashed:
    a,b,v=row;assert digest(b"L"+v.to_bytes(8,"big") if v is not None else b"B"+a+b)==x
   return row
  def change(x,lo,hi,k,v):
   if hi-lo==1:return node(v=v)
   a,b,_=get(x);m=(lo+hi)//2
   return node(change(a,lo,m,k,v),b) if k<m else node(a,change(b,m,hi,k,v))
  def find(x,lo,hi,k):
   a,b,v=get(x)
   if hi-lo==1:return v
   m=(lo+hi)//2
   return find(a,lo,m,k) if k<m else find(b,m,hi,k)
  c.execute("INSERT INTO roots VALUES(0,?)",(build(0,n),))
 c.commit()
 before=bytes_db(p);table="mapping" if model in ("copy","interval") else "nodes"
 start_rows=c.execute("SELECT count(*) FROM "+table).fetchone()[0]
 times=[]
 for g,k in enumerate(edits,1):
  def update():
   c.execute("BEGIN IMMEDIATE");v=n+g
   c.execute("INSERT INTO payload VALUES(?,?)",(v,value(k,g)))
   if model=="copy":
    c.execute("INSERT INTO mapping SELECT ?,k,v FROM mapping WHERE g=?",(g,g-1));c.execute("UPDATE mapping SET v=? WHERE g=? AND k=?",(v,g,k))
   elif model=="interval":
    c.execute("INSERT INTO mapping VALUES(?,?,?)",(k,g,v))
   else:
    old=c.execute("SELECT r FROM roots WHERE g=?",(g-1,)).fetchone()[0]
    c.execute("INSERT INTO roots VALUES(?,?)",(g,change(old,0,n,k,v)))
   c.commit()
  _,t=timed(update);times.append(t)
 growth=bytes_db(p)-before;end_rows=c.execute("SELECT count(*) FROM "+table).fetchone()[0]
 def read(g,k):
  if model=="copy":v=c.execute("SELECT v FROM mapping WHERE g=? AND k=?",(g,k)).fetchone()[0]
  elif model=="interval":v=c.execute("SELECT v FROM mapping WHERE k=? AND g<=? ORDER BY g DESC LIMIT 1",(k,g)).fetchone()[0]
  else:v=find(c.execute("SELECT r FROM roots WHERE g=?",(g,)).fetchone()[0],0,n,k)
  return c.execute("SELECT body FROM payload WHERE id=?",(v,)).fetchone()[0]
 states=oracle(n,edits);r=random.Random(901);read_times=[];current=[]
 for _ in range(96):
  g=r.randrange(len(states));k=r.randrange(n);got,t=timed(lambda:read(g,k));assert got==states[g][k];read_times.append(t)
  got,t=timed(lambda:read(len(edits),k));assert got==states[-1][k];current.append(t)
 # Verify every current object, and two full historical states.
 for g in (0,len(edits)//2,len(edits)):
  for k in range(n):assert read(g,k)==states[g][k]
 assert c.execute("PRAGMA integrity_check").fetchone()==("ok",)
 # Hashing covers map nodes including leaf version IDs, NOT payload bytes or trusted root.
 # Prove a changed child is detected on the traversed path, then roll back.
 if model=="merkle":
  root=c.execute("SELECT r FROM roots WHERE g=?",(len(edits),)).fetchone()[0]
  c.execute("UPDATE nodes SET a=b WHERE id=?",(root,))
  try:read(len(edits),0)
  except AssertionError:pass
  else:raise AssertionError("tampered node accepted")
  c.rollback()
 c.close()
 expected={"copy":n*len(edits),"interval":len(edits),"tree":len(edits)*n.bit_length(),"merkle":len(edits)*n.bit_length()}[model]
 assert end_rows-start_rows==expected
 return {"model":model,"round":round_id,"n":n,"edits":len(edits),"initial_bytes":before,"final_bytes":before+growth,"growth_bytes":growth,"new_map_rows":end_rows-start_rows,"write":stats(times),"history_read":stats(read_times),"current_read":stats(current),"historical_checks":96+3*n,"journal":"DELETE/EXTRA","scope":"isolated mapping model; no authorization, receipts, GC, or branch workloads"}
results=[]
def emit(x):
 results.append(x);print(json.dumps(x,ensure_ascii=False),flush=True)
 with (out/"results.json").open("w") as f:json.dump(results,f,indent=2)
for n in sizes:
 edits=workload(n)
 with tempfile.TemporaryDirectory(dir=out) as d:emit(run_kernel(n,edits,pathlib.Path(d)))
 models=["copy","interval","tree","merkle"]
 for r in range(args.rounds):
  # rotate order to reduce systematic first/last bias
  for model in models[r:]+models[:r]:
   with tempfile.TemporaryDirectory(dir=out) as d:emit(run_model(model,n,edits,pathlib.Path(d),r+1))
print("SR_COMPARE_PASS",flush=True)
