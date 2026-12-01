#!/usr/bin/env python3
"""SR-007A isolated group commit over actual fresh v5 schema.
Trusted Python fixture, not broker/ABI. Sequential prequeued one-object int
requests with explicit generations; no production DB. Independent savepoints
reject semantic failures, any unexpected I/O error aborts outer group.
"""
import argparse,hashlib,json,pathlib,sqlite3,statistics,subprocess,sys,tempfile,time,select
KEY="synthetic group fixture"
def h(b):return hashlib.sha256(b).hexdigest()
def connect(path,mode):
 c=sqlite3.connect(path,timeout=10)
 assert c.execute("PRAGMA journal_mode="+mode).fetchone()==(mode.lower(),)
 c.execute("PRAGMA synchronous="+("EXTRA" if mode=="DELETE" else "FULL"))
 assert c.execute("PRAGMA synchronous").fetchone()==(3 if mode=="DELETE" else 2,)
 c.execute("PRAGMA foreign_keys=ON")
 if mode=="WAL":c.execute("PRAGMA wal_autocheckpoint=1000")
 return c
def init(path,store,n,mode):
 def call(*args):return subprocess.check_output([store,str(path),*map(str,args)],timeout=20).decode().strip()
 call("init");g=0
 for i in range(1,n+1,32):
  call("put",g,*[x for k in range(i,min(i+32,n+1)) for x in (k,"int",0)]);g+=1
 cap=call("admin-issue",1,15);rootcap=cap
 for _ in range(4):cap=call("cap-delegate",cap,15)
 c=connect(path,mode)
 return c,g,cap,rootcap
def head(c):return c.execute("SELECT generation,root FROM state").fetchone()
def request(i,g,cap,v):return (h(("sr007:"+str(i)).encode()),g,cap,v)
class Reject(Exception):pass
def stage(c,r):
 req,g,cap,v=r
 token=h(bytes.fromhex(cap))
 # v5 hashes the ASCII hexadecimal bearer, not raw bytes: caller supplies
 # exact token digest from trusted fixture after validating actual CLI.
 token=h(cap.encode())
 fp=h(b"sedra-cap-put-once-v1\0"+b"".join(len(a.encode()).to_bytes(8,"big")+a.encode() for a in (str(g),"1","int",str(v),cap)))
 row=c.execute("SELECT c.id FROM live_caps l JOIN caps c ON c.token=l.token WHERE l.token=? AND l.object_id=1 AND (l.rights&2)=2 AND NOT EXISTS(SELECT 1 FROM confidential WHERE object_id=1)",(token,)).fetchone()
 if row is None:raise Reject("DENIED")
 old=c.execute("SELECT digest,generation FROM receipts WHERE request_id=?",(req,)).fetchone()
 if old:
  if old[0]!=fp:raise Reject("ID_CONFLICT")
  return ("COMMITTED",old[1])
 gen,root=head(c)
 if gen!=g:raise Reject("GEN_CONFLICT")
 if c.execute("SELECT count(*) FROM receipts").fetchone()[0]>=4096:raise Reject("FULL")
 assert c.execute("SELECT kind FROM objects WHERE id=1").fetchone()==("int",)
 assert c.execute("SELECT 1 FROM entries WHERE root=? AND object_id=1",(root,)).fetchone()
 rnew=c.execute("INSERT INTO roots(parent) VALUES(?)",(root,)).lastrowid
 c.execute("INSERT INTO entries SELECT ?,object_id,version FROM entries WHERE root=?",(rnew,root))
 version=c.execute("INSERT INTO versions(object_id,payload) VALUES(1,?)",(str(v).encode(),)).lastrowid
 c.execute("UPDATE entries SET version=? WHERE root=? AND object_id=1",(version,rnew))
 c.execute("UPDATE state SET generation=?,root=? WHERE singleton=1",(g+1,rnew))
 c.execute("INSERT INTO authority_events(action,cap_id) VALUES('write',?)",row)
 c.execute("INSERT INTO receipts VALUES(?,?,?)",(req,fp,g+1))
 return ("COMMITTED",g+1)
def batch(c,reqs,barrier=None):
 c.execute("BEGIN IMMEDIATE");out=[]
 try:
  assert c.execute("PRAGMA application_id").fetchone()==(1396986447,) and c.execute("PRAGMA user_version").fetchone()==(5,)
  for r in reqs:
   c.execute("SAVEPOINT item")
   try:out.append(stage(c,r))
   except Reject as e:c.execute("ROLLBACK TO item");out.append((str(e),))
   c.execute("RELEASE item")
  if barrier=="before":print("BEFORE",flush=True);sys.stdin.readline()
  c.commit()
  if barrier=="after":print("AFTER",flush=True);sys.stdin.readline()
  return out
 except BaseException:
  c.rollback();raise
def check(c,g,n):
 gen,root=head(c);assert gen==g+n
 assert c.execute("SELECT count(*) FROM receipts").fetchone()==(n,)
 assert c.execute("SELECT v.payload FROM entries e JOIN versions v ON v.id=e.version WHERE e.root=? AND e.object_id=1",(root,)).fetchone()==(str(n).encode(),)
 assert c.execute("PRAGMA integrity_check").fetchone()==("ok",)
 assert not c.execute("PRAGMA foreign_key_check").fetchall()
def bench(path,store,mode,k,r):
 c,g,cap,_=init(path,store,1024,mode);lat=[];N=128
 start=time.perf_counter_ns()
 for i in range(0,N,k):
  reqs=[request(j,g+j-1,cap,j) for j in range(i+1,i+k+1)]
  t=time.perf_counter_ns();out=batch(c,reqs);lat.append((time.perf_counter_ns()-t)/1e6)
  assert out==[("COMMITTED",g+j) for j in range(i+1,i+k+1)]
 elapsed=(time.perf_counter_ns()-start)/1e9
 check(c,g,N)
 # Each original receipt still exists and original historical value can be retrieved.
 for j in range(1,N+1):
  assert batch(c,[request(j,g+j-1,cap,j)])==[("COMMITTED",g+j)]
 # Old v5 executable can recognize exact requests after candidate commits.
 c.close()
 raw=subprocess.check_output([store,str(path),"cap-put-once",*([request(1,g,cap,1)[0],str(g),"1","int","1",cap])],timeout=20).decode().strip()
 assert raw=="COMMITTED|"+str(g+1),raw
 return dict(mode=mode,batch=k,round=r,operations=N,elapsed_s=round(elapsed,6),ops_s=round(N/elapsed,3),group_p50_ms=round(statistics.median(lat),4),group_p95_ms=round(sorted(lat)[(95*len(lat)+99)//100-1],4),amortized_ms=round(elapsed*1000/N,4))
def semantic(path,store):
 c,g,cap,rootcap=init(path,store,128,"DELETE")
 a=request(1,g,cap,1);b=request(2,g+1,cap,2)
 assert batch(c,[a,request(9,g,cap,99),b])==[("COMMITTED",g+1),("GEN_CONFLICT",),("COMMITTED",g+2)]
 assert batch(c,[a,request(1,g+2,cap,9)])==[("COMMITTED",g+1),("ID_CONFLICT",)]
 c.execute("UPDATE caps SET revoked=1 WHERE token=?",(h(rootcap.encode()),));c.commit()
 assert batch(c,[a,request(3,g+2,cap,3)])==[("DENIED",),("DENIED",)]
 check(c,g,2);c.close();print("PASS stale item, replay, mismatch and revoked ancestor; exactly two commits",flush=True)
def fault(path,store,phase,mode):
 c,g,cap,_=init(path,store,128,mode);c.close()
 p=subprocess.Popen([sys.executable,__file__,"--worker",str(path),mode,phase,str(g)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
 try:
  p.stdin.write((cap+"\n").encode());p.stdin.flush()
  assert select.select([p.stdout],[],[],30)[0] and p.stdout.readline().strip()==phase.upper().encode()
  p.kill();assert p.wait(timeout=10)==-9
 finally:
  if p.poll() is None:p.kill();p.wait(timeout=10)
  p.stdin.close();p.stdout.close();p.stderr.close()
 c=connect(path,mode)
 if phase=="before":assert head(c)[0]==g and c.execute("SELECT count(*) FROM receipts").fetchone()==(0,)
 else:check(c,g,16)
 reqs=[request(i,g+i-1,cap,i) for i in range(1,17)]
 assert batch(c,reqs)==[("COMMITTED",g+i) for i in range(1,17)]
 check(c,g,16);c.close();print("PASS",mode,phase,"SIGKILL; recovered exactly 16 requests",flush=True)
if len(sys.argv)>1 and sys.argv[1]=="--worker":
 _,_,path,mode,phase,g=sys.argv;cap=sys.stdin.readline().strip();c=connect(path,mode)
 batch(c,[request(i,int(g)+i-1,cap,i) for i in range(1,17)],phase);sys.exit()
p=argparse.ArgumentParser();p.add_argument("--store",required=True);p.add_argument("--out",required=True);a=p.parse_args()
out=pathlib.Path(a.out);out.mkdir(mode=0o700,exist_ok=False);records=[]
for mode in ("DELETE","WAL"):
 for r in (1,2):
  for k in ((1,4,16,64) if r==1 else (64,16,4,1)):
   with tempfile.TemporaryDirectory(dir=out) as d:
    x=bench(pathlib.Path(d)/"db",a.store,mode,k,r);records.append(x);print("RESULT",json.dumps(x),flush=True)
with tempfile.TemporaryDirectory(dir=out) as d:semantic(pathlib.Path(d)/"db",a.store)
for mode in ("DELETE","WAL"):
 for phase in ("before","after"):
  with tempfile.TemporaryDirectory(dir=out) as d:fault(pathlib.Path(d)/"db",a.store,phase,mode)
(out/"results.json").write_text(json.dumps(records,indent=2)+"\n")
print("GROUP_PASS",len(records),sum(x["operations"] for x in records),flush=True)
