#!/usr/bin/env python3
"""SR-003B: branch-capable layouts, identical synthetic public histories.
No security equivalence to v5, no GC, fixed key domain. SQLite DELETE/EXTRA.
"""
import argparse,hashlib,json,pathlib,random,sqlite3,statistics,struct,tempfile,time,subprocess
p=argparse.ArgumentParser()
p.add_argument("--out",required=True);p.add_argument("--store",required=True)
p.add_argument("--rounds",type=int,default=3);p.add_argument("--sizes",default="1024,4096")
args=p.parse_args();assert 1<=args.rounds<=3
sizes=[int(s) for s in args.sizes.split(",")];assert all(n in (1024,4096) for n in sizes)
out=pathlib.Path(args.out);out.mkdir(mode=0o700,exist_ok=False)
def timing(fn):
 t=time.perf_counter_ns();v=fn();return v,time.perf_counter_ns()-t
def metrics(a):
 s=sorted(a);return dict(p50_ms=round(statistics.median(s)/1e6,5),p95_ms=round(s[(95*len(s)+99)//100-1]/1e6,5))
def payload(v):return ("revision-%08d"%v).encode()
def workload(n,mode):
 rng=random.Random(92011+n);states=[tuple(range(1,n+1))];ops=[];depth=[0];v=n
 for t in range(1,193):
  parent=t-1
  if mode=="fork" and t%5==0:parent=rng.randrange(t-1)
  keys=rng.sample(range(n),8 if t%12==0 else 1)
  if t%5==0:keys[0]=0
  keys=list(dict.fromkeys(keys));changes=[]
  a=list(states[parent])
  for k in keys:
   v+=1;a[k]=v;changes.append((k,v))
  states.append(tuple(a));ops.append((parent,changes));depth.append(depth[parent]+1)
 return states,ops,max(depth)
def candidates(n,mode,model,root,round_id):
 states,ops,depth=workload(n,mode)
 path=root/"data.db";c=sqlite3.connect(path)
 assert c.execute("PRAGMA journal_mode=DELETE").fetchone()==("delete",)
 c.execute("PRAGMA synchronous=EXTRA");assert c.execute("PRAGMA synchronous").fetchone()==(3,)
 c.executescript("CREATE TABLE payload(v INTEGER PRIMARY KEY, b BLOB NOT NULL); CREATE TABLE roots(id INTEGER PRIMARY KEY, parent INTEGER, depth INTEGER NOT NULL, node BLOB);")
 c.executemany("INSERT INTO payload VALUES(?,?)",[(i,payload(i)) for i in range(1,n+1)])
 if model=="copy":
  c.execute("CREATE TABLE map(r INTEGER,k INTEGER,v INTEGER,PRIMARY KEY(r,k)) WITHOUT ROWID")
  c.executemany("INSERT INTO map VALUES(0,?,?)",enumerate(states[0]))
  def get(r,k):return c.execute("SELECT v FROM map WHERE r=? AND k=?",(r,k)).fetchone()[0]
  def write(r,parent,changes):
   c.execute("INSERT INTO roots VALUES(?,?,0,NULL)",(r,parent))
   c.execute("INSERT INTO map SELECT ?,k,v FROM map WHERE r=?",(r,parent))
   c.executemany("UPDATE map SET v=? WHERE r=? AND k=?",[(v,r,k) for k,v in changes])
  tables=["map"]
  c.execute("INSERT INTO roots VALUES(0,NULL,0,NULL)")
 elif model in ("delta","checkpoint32"):
  # Nearest ancestor lookup, no sibling leakage. Checkpoint bounds depth to <=31.
  c.execute("CREATE TABLE map(r INTEGER,k INTEGER,v INTEGER,PRIMARY KEY(r,k)) WITHOUT ROWID")
  c.executemany("INSERT INTO map VALUES(0,?,?)",enumerate(states[0]))
  c.execute("INSERT INTO roots VALUES(0,NULL,0,NULL)")
  def get(r,k):
   return c.execute("""WITH RECURSIVE chain(id,d) AS (
    SELECT ?,0 UNION ALL SELECT roots.parent,chain.d+1 FROM chain JOIN roots ON roots.id=chain.id WHERE roots.depth>0)
    SELECT map.v FROM chain JOIN map ON map.r=chain.id AND map.k=? ORDER BY chain.d LIMIT 1""",(r,k)).fetchone()[0]
  def write(r,parent,changes):
   dep=c.execute("SELECT depth FROM roots WHERE id=?",(parent,)).fetchone()[0]+1
   if model=="checkpoint32" and dep>=32:
    # SQL computes closest version for every key; never builds from oracle.
    c.execute("INSERT INTO roots VALUES(?,?,0,NULL)",(r,parent))
    c.execute("""INSERT INTO map WITH RECURSIVE chain(id,d) AS (
     SELECT ?,0 UNION ALL SELECT roots.parent,chain.d+1 FROM chain JOIN roots ON roots.id=chain.id WHERE roots.depth>0),
     ranked AS (SELECT map.k,map.v,ROW_NUMBER() OVER(PARTITION BY map.k ORDER BY chain.d) rn FROM chain JOIN map ON map.r=chain.id)
     SELECT ?,k,v FROM ranked WHERE rn=1""",(parent,r))
    c.executemany("UPDATE map SET v=? WHERE r=? AND k=?",[(v,r,k) for k,v in changes])
   else:
    c.execute("INSERT INTO roots VALUES(?,?,?,NULL)",(r,parent,dep))
    c.executemany("INSERT INTO map VALUES(?,?,?)",[(r,k,v) for k,v in changes])
  tables=["map"]
 else:
  hashed=model=="hashed_page";width=32
  c.execute("CREATE TABLE nodes(id "+("BLOB PRIMARY KEY" if hashed else "INTEGER PRIMARY KEY")+", body BLOB NOT NULL)")
  def save(body):
   if hashed:
    h=hashlib.sha256(body).digest()
    c.execute("INSERT OR IGNORE INTO nodes VALUES(?,?)",(h,body))
    assert c.execute("SELECT body FROM nodes WHERE id=?",(h,)).fetchone()==(body,)
    return h
   return c.execute("INSERT INTO nodes(body) VALUES(?)",(body,)).lastrowid
  def packid(x):return x if hashed else struct.pack(">Q",x)
  def unpackid(x):return x if hashed else struct.unpack(">Q",x)[0]
  def fetch(x):
   b=c.execute("SELECT body FROM nodes WHERE id=?",(x,)).fetchone()[0]
   if hashed:assert hashlib.sha256(b).digest()==x
   return b
  def leaf(vals):return b"L"+struct.pack(">32Q",*vals)
  def pair(a,b):return b"B"+packid(a)+packid(b)
  def children(b):
   assert b[:1]==b"B";w=32 if hashed else 8
   return unpackid(b[1:1+w]),unpackid(b[1+w:])
  def build(lo,hi):
   if hi-lo==width:return save(leaf(range(lo+1,hi+1)))
   mid=(lo+hi)//2;return save(pair(build(lo,mid),build(mid,hi)))
  c.execute("INSERT INTO roots VALUES(0,NULL,0,?)",(build(0,n),))
  def get(r,k):
   x=c.execute("SELECT node FROM roots WHERE id=?",(r,)).fetchone()[0];lo=0;hi=n
   while hi-lo>width:
    a,b=children(fetch(x));m=(lo+hi)//2
    if k<m:x=a;hi=m
    else:x=b;lo=m
   raw=fetch(x);assert raw[:1]==b"L"
   return struct.unpack_from(">Q",raw,1+8*(k-lo))[0]
  def update(x,lo,hi,changes):
   if not changes:return x
   raw=fetch(x)
   if hi-lo==width:
    assert raw[:1]==b"L";v=list(struct.unpack(">32Q",raw[1:]))
    for k,i in changes:v[k-lo]=i
    return save(leaf(v))
   a,b=children(raw);m=(lo+hi)//2
   return save(pair(update(a,lo,m,[(k,v) for k,v in changes if k<m]),update(b,m,hi,[(k,v) for k,v in changes if k>=m])))
  def write(r,parent,changes):
   x=c.execute("SELECT node FROM roots WHERE id=?",(parent,)).fetchone()[0]
   c.execute("INSERT INTO roots VALUES(?,?,0,?)",(r,parent,update(x,0,n,changes)))
  tables=["nodes"]
 c.commit();initial=path.stat().st_size
 before=sum(c.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in tables)
 lat=[]
 for i,(parent,changes) in enumerate(ops,1):
  def commit():
   c.execute("BEGIN IMMEDIATE");c.executemany("INSERT INTO payload VALUES(?,?)",[(v,payload(v)) for _,v in changes]);write(i,parent,changes);c.commit()
  _,t=timing(commit);lat.append(t)
 growth=path.stat().st_size-initial
 after=sum(c.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in tables)
 rng=random.Random(718);reads=[]
 # Same full values verified at identical sampled histories; sibling-specific keys included.
 for i in range(len(states)):
  for k in {0,rng.randrange(n),rng.randrange(n)}:
   def rd():
    v=get(i,k);return v,c.execute("SELECT b FROM payload WHERE v=?",(v,)).fetchone()[0]
   (v,b),t=timing(rd);assert v==states[i][k] and b==payload(v);reads.append(t)
 for i in (0,96,192):
  for k in range(n):assert get(i,k)==states[i][k]
 assert c.execute("PRAGMA integrity_check").fetchone()==("ok",)
 c.close()
 return dict(model=model,n=n,mode=mode,round=round_id,writes=len(ops),changed=sum(len(a) for _,a in ops),forks=sum(p!=i-1 for i,(p,_) in enumerate(ops,1)),max_lineage=depth,growth_bytes=growth,new_map_rows=after-before,write=metrics(lat),read=metrics(reads),checks=len(reads)+3*n)
def kernel(n,mode,root):
 states,ops,depth=workload(n,mode);db=root/"v5.db"
 def call(*a):return subprocess.check_output([args.store,str(db),*map(str,a)],stderr=subprocess.PIPE,timeout=30).decode().strip()
 call("init");g=0
 for start in range(0,n,32):
  call("put",g,*[x for k in range(start,min(start+32,n)) for x in (k+1,"text",payload(k+1).decode())]);g+=1
 def head():return tuple(map(int,call("head").split("|")))
 roots=[head()[1]];initial=db.stat().st_size;lat=[];checkout=[]
 for i,(parent,changes) in enumerate(ops,1):
  if parent!=i-1:
   _,t=timing(lambda:call("checkout",g,roots[parent]));checkout.append(t);g+=1;assert head()==(g,roots[parent])
  _,t=timing(lambda:call("put",g,*[x for k,v in changes for x in (k+1,"text",payload(v).decode())]));g+=1;lat.append(t)
  gg,r=head();assert gg==g;roots.append(r)
 rng=random.Random(718);checks=0
 for i in range(len(states)):
  for k in {0,rng.randrange(n),rng.randrange(n)}:
   kind,b=call("read",roots[i],k+1).split("|");assert kind=="text" and bytes.fromhex(b)==payload(states[i][k]);checks+=1
 assert call("integrity")=="ok"
 return dict(model="v5_cli",n=n,mode=mode,writes=len(ops),forks=len(checkout),max_lineage=depth,growth_bytes=db.stat().st_size-initial,write=metrics(lat),checkout=metrics(checkout) if checkout else None,checks=checks)
records=[]
def emit(x):
 records.append(x);print(json.dumps(x),flush=True);(out/"results.json").write_text(json.dumps(records,indent=2)+"\n")
for n in sizes:
 for mode in ("linear","fork"):
  if mode=="fork":
   with tempfile.TemporaryDirectory(dir=out) as d:emit(kernel(n,mode,pathlib.Path(d)))
  models=["copy","delta","checkpoint32","page","hashed_page"]
  for r in range(args.rounds):
   for m in models[r:]+models[:r]:
    with tempfile.TemporaryDirectory(dir=out) as d:emit(candidates(n,mode,m,pathlib.Path(d),r+1))
print("SR_BRANCH_PASS",len(records),sum(x["checks"] for x in records),flush=True)
