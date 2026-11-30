#!/usr/bin/env python3
"""SR-005A: isolated durable receipt lifecycle. Synthetic data only.
Strict ordered stream, explicit acknowledgement, no auto expiry or implicit retry.
Not a v5/v6 ABI, no external effects, no physical power-loss qualification.
"""
import argparse, hashlib, json, os, pathlib, random, select, sqlite3, struct, subprocess, sys, tempfile, time
WINDOW=16
MAX_STREAMS=8
MAX_SEQ=2**63-2
SCHEMA="""
CREATE TABLE streams(id INTEGER PRIMARY KEY AUTOINCREMENT, epoch INTEGER NOT NULL, floor INTEGER NOT NULL DEFAULT 0, high INTEGER NOT NULL DEFAULT 0, token TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0, CHECK(floor<=high));
CREATE TABLE receipts(stream INTEGER REFERENCES streams(id),epoch INTEGER,seq INTEGER,digest TEXT NOT NULL,g INTEGER NOT NULL,result INTEGER NOT NULL,PRIMARY KEY(stream,epoch,seq)) WITHOUT ROWID;
CREATE TABLE live(g INTEGER NOT NULL, value INTEGER NOT NULL);
CREATE TABLE roots(id INTEGER PRIMARY KEY AUTOINCREMENT, value INTEGER NOT NULL);
INSERT INTO live VALUES(0,0);
INSERT INTO roots(value) VALUES(0);
"""
def open_db(p):
 c=sqlite3.connect(p,timeout=10)
 assert c.execute("PRAGMA journal_mode=DELETE").fetchone()==("delete",)
 c.execute("PRAGMA synchronous=EXTRA");c.execute("PRAGMA foreign_keys=ON")
 return c
def digest(b):return hashlib.sha256(b).hexdigest()
def new(c,key):
 with c:
  assert c.execute("SELECT count(*) FROM streams").fetchone()[0]<MAX_STREAMS
  return c.execute("INSERT INTO streams(epoch,token) VALUES(1,?)",(digest(key),)).lastrowid
def read(c):return c.execute("SELECT g,value FROM live").fetchone()
def stream(c,s,k):
 return c.execute("SELECT epoch,floor,high FROM streams WHERE id=? AND token=? AND revoked=0",(s,digest(k))).fetchone()
def perform(c,s,k,e,n,g,delta,barrier=None):
 # Full request digest includes expected generation, identity, epoch, sequence and action.
 if not (1<=n<=MAX_SEQ and 0<=g<=MAX_SEQ and -1000<=delta<=1000 and 1<=s<=MAX_SEQ and 1<=e<=MAX_SEQ):return ("INVALID",)
 fp=digest(struct.pack(">QQQQq",s,e,n,g,delta))
 c.execute("BEGIN IMMEDIATE")
 try:
  st=stream(c,s,k)
  if st is None:return ("UNKNOWN",)
  epoch,floor,high=st
  if e<epoch:return ("EXPIRED",)
  if e!=epoch:return ("UNKNOWN",)
  if n<=floor:return ("EXPIRED",)
  if n<=high:
   row=c.execute("SELECT digest,g,result FROM receipts WHERE stream=? AND epoch=? AND seq=?",(s,e,n)).fetchone()
   assert row is not None
   return ("COMMITTED",row[1],row[2]) if row[0]==fp else ("CONFLICT_ID",)
  if n!=high+1:return ("GAP",)
  if high-floor>=WINDOW:return ("WINDOW_FULL",)
  old,v=read(c)
  if g!=old:return ("CONFLICT_GENERATION",)
  if g>=MAX_SEQ:return ("INVALID",)
  v+=delta
  c.execute("UPDATE live SET g=?,value=?",(g+1,v))
  c.execute("INSERT INTO roots(value) VALUES(?)",(v,))
  c.execute("INSERT INTO receipts VALUES(?,?,?,?,?,?)",(s,e,n,fp,g+1,v))
  c.execute("UPDATE streams SET high=? WHERE id=?",(n,s))
  if barrier=="before":print("BEFORE_COMMIT",flush=True);sys.stdin.readline()
  c.commit()
  if barrier=="after":print("AFTER_COMMIT",flush=True);sys.stdin.readline()
  return ("COMMITTED",g+1,v)
 finally:
  if c.in_transaction:c.rollback()
def receipt(c,s,k,e,n):
 with c:
  c.execute("BEGIN IMMEDIATE")
  st=stream(c,s,k)
  if st is None:return ("UNKNOWN",)
  epoch,floor,high=st
  if e<epoch or (e==epoch and n<=floor and n>0):return ("EXPIRED",)
  if e!=epoch or n>high or n<=0:return ("UNKNOWN",)
  r=c.execute("SELECT g,result FROM receipts WHERE stream=? AND epoch=? AND seq=?",(s,e,n)).fetchone()
  assert r is not None
  return ("COMMITTED",*r)
def ack(c,s,k,e,n,barrier=None):
 with c:
  c.execute("BEGIN IMMEDIATE");st=stream(c,s,k)
  if st is None:return ("UNKNOWN",)
  epoch,floor,high=st
  if e!=epoch or not (floor<=n<=high):return ("INVALID",)
  c.execute("UPDATE streams SET floor=? WHERE id=?",(n,s))
  c.execute("DELETE FROM receipts WHERE stream=? AND epoch=? AND seq<=?",(s,e,n))
  if barrier=="before":print("BEFORE_COMMIT",flush=True);sys.stdin.readline()
  c.commit()
  if barrier=="after":print("AFTER_COMMIT",flush=True);sys.stdin.readline()
  return ("ACKNOWLEDGED",n)
def rotate(c,s,k,e):
 # Explicit trusted client lifecycle; no loss of unacknowledged detail.
 with c:
  c.execute("BEGIN IMMEDIATE");st=stream(c,s,k)
  if st is None:return ("UNKNOWN",)
  epoch,floor,high=st
  if epoch!=e or floor!=high or epoch>=MAX_SEQ:return ("INVALID",)
  c.execute("UPDATE streams SET epoch=epoch+1,high=0,floor=0 WHERE id=?",(s,))
  return ("ROTATED",epoch+1)
def checkout(c,r):
 with c:
  c.execute("BEGIN IMMEDIATE")
  v=c.execute("SELECT value FROM roots WHERE id=?",(r,)).fetchone()[0]
  c.execute("UPDATE live SET g=g+1,value=?",(v,))
def count(c):return c.execute("SELECT count(*) FROM receipts").fetchone()[0]
def verify(c):
 for s,e,f,h in c.execute("SELECT id,epoch,floor,high FROM streams"):
  assert 0<=h-f<=WINDOW
  assert [x[0] for x in c.execute("SELECT seq FROM receipts WHERE stream=? AND epoch=? ORDER BY seq",(s,e))]==list(range(f+1,h+1))
 assert c.execute("PRAGMA integrity_check").fetchone()==("ok",)
 assert not c.execute("PRAGMA foreign_key_check").fetchall()
KEY=b"synthetic-only-A"
def init(p):
 c=open_db(p);c.executescript(SCHEMA);s=new(c,KEY);assert s==1;return c
def ck(s):print("PASS",s,flush=True)
def fault(p,kind,phase):
 c=init(p)
 if kind=="ack":assert perform(c,1,KEY,1,1,0,9)==("COMMITTED",1,9)
 c.close()
 child=subprocess.Popen([sys.executable,__file__,"--worker",str(p),kind,phase],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
 try:
  assert select.select([child.stdout],[],[],20)[0]
  assert child.stdout.readline().strip()==(phase.upper()+"_COMMIT").encode()
  child.kill();assert child.wait(timeout=10)==-9
 finally:
  if child.poll() is None:child.kill();child.wait(timeout=10)
  child.stdin.close();child.stdout.close();child.stderr.close()
 c=open_db(p)
 if kind=="write":
  expected=(0,0) if phase=="before" else (1,9)
  assert read(c)==expected
  assert receipt(c,1,KEY,1,1)==(("UNKNOWN",) if phase=="before" else ("COMMITTED",1,9))
  assert perform(c,1,KEY,1,1,0,9)==("COMMITTED",1,9) and read(c)==(1,9)
 else:
  assert read(c)==(1,9)
  assert receipt(c,1,KEY,1,1)==(("COMMITTED",1,9) if phase=="before" else ("EXPIRED",))
  assert perform(c,1,KEY,1,1,0,9)==(("COMMITTED",1,9) if phase=="before" else ("EXPIRED",))
 verify(c);c.close();ck(kind+" SIGKILL "+phase+" commit")
def main(out):
 out.mkdir(mode=0o700,exist_ok=False)
 p=out/"bounded.db";c=init(p);s=1;k=KEY
 assert perform(c,s,k,1,2,0,1)==("GAP",)
 assert perform(c,s,k,1,1,2,1)==("CONFLICT_GENERATION",)
 assert count(c)==0 and read(c)==(0,0);ck("gap and stale generation do not consume sequence")
 for n in range(1,WINDOW+1):assert perform(c,s,k,1,n,n-1,1)==("COMMITTED",n,n)
 assert perform(c,s,k,1,WINDOW+1,WINDOW,1)==("WINDOW_FULL",)
 assert perform(c,s,k,1,1,0,1)==("COMMITTED",1,1)
 assert perform(c,s,k,1,1,0,2)==("CONFLICT_ID",)
 assert rotate(c,s,k,1)==("INVALID",);ck("window backpressure, exact replay, digest mismatch, no unacknowledged rotation")
 assert ack(c,s,b"wrong",1,16)==("UNKNOWN",)
 assert ack(c,s,k,1,17)==("INVALID",)
 assert ack(c,s,k,1,16)==("ACKNOWLEDGED",16) and count(c)==0
 assert receipt(c,s,k,1,1)==("EXPIRED",)
 assert perform(c,s,k,1,1,16,500)==("EXPIRED",)
 assert read(c)==(16,16);ck("acknowledged prefix refuses reuse even with fresh generation and changed payload")
 # Independent stream namespaces and current grant check.
 s2=new(c,b"B");assert perform(c,s2,b"B",1,1,16,2)==("COMMITTED",17,18)
 assert receipt(c,s,b"B",1,1)==("UNKNOWN",)
 assert receipt(c,s2,k,1,1)==("UNKNOWN",)
 c.execute("UPDATE streams SET revoked=1 WHERE id=?",(s2,));c.commit()
 assert receipt(c,s2,b"B",1,1)==("UNKNOWN",);assert ack(c,s2,b"B",1,1)==("UNKNOWN",)
 ck("independent stream scope and revocation")
 checkout(c,1);assert read(c)==(18,0);assert perform(c,s,k,1,1,18,1)==("EXPIRED",)
 assert rotate(c,s,k,1)==("ROTATED",2)
 assert perform(c,s,k,1,17,18,1)==("EXPIRED",)
 ck("checkout leaves floor/epoch intact; old epoch cannot execute")
 # 8192 new commits, crossing the old total 4096 limit twice. Same durable
 # profile; sample every completed request after explicit client acknowledgement.
 N=8192;peak=0;lat=[];acked=0
 start=time.perf_counter()
 for n in range(1,N+1):
  g,v=read(c);t=time.perf_counter()
  assert perform(c,s,k,2,n,g,1)==("COMMITTED",g+1,v+1)
  lat.append((time.perf_counter()-t)*1000);peak=max(peak,count(c))
  if n%WINDOW==0:
   for q in range(n-WINDOW+1,n+1):assert receipt(c,s,k,2,q)[0]=="COMMITTED"
   assert ack(c,s,k,2,n)==("ACKNOWLEDGED",n);acked=n
   assert perform(c,s,k,2,n,g+1,1)==("EXPIRED",)
 elapsed=time.perf_counter()-start
 assert acked==N and count(c)==1 and peak==WINDOW+1 and read(c)==(N+18,N)
 verify(c);ck("8192 further commits, bounded retained detail, expired reuse denied")
 # Retired identity is not recycled even when revoked; quota fail closed.
 for _ in range(MAX_STREAMS-2):new(c,b"fixture")
 try:new(c,b"overflow")
 except AssertionError:pass
 else:raise AssertionError("stream quota bypass")
 ck("stream quota fail closed")
 c.close();c=open_db(p);assert receipt(c,s,k,2,N)==("EXPIRED",);verify(c);c.close()
 ck("floor survives reopen")
 for kind in ("write","ack"):
  for phase in ("before","after"):fault(out/(kind+"-"+phase+".db"),kind,phase)
 # Independent actual writer processes contend for same sequence with differing payload.
 race=out/"race.db";c=init(race);c.close()
 procs=[subprocess.Popen([sys.executable,__file__,"--race",str(race),str(x)],stdout=subprocess.PIPE,stderr=subprocess.PIPE) for x in (4,7)]
 outcomes=[]
 for proc in procs:
  a,b=proc.communicate(timeout=30);assert proc.returncode==0,b;outcomes.append(json.loads(a))
 assert sorted(x[0] for x in outcomes)==["COMMITTED","CONFLICT_ID"]
 c=open_db(race);assert read(c)[0]==1 and count(c)==1;verify(c);c.close();ck("two writers same sequence, distinct payload, one commit")
 lat.sort()
 summary={"new_commits":N,"window_per_stream":WINDOW,"stream_limit":MAX_STREAMS,"peak_receipts_total":peak,"remaining_receipts":1,"elapsed_seconds":round(elapsed,3),"commit_p50_ms":round(lat[len(lat)//2],4),"commit_p95_ms":round(lat[(95*len(lat)+99)//100-1],4),"process_crashes":4,"groups":13,"scope":"synthetic single-object state, no v5/v6 integration; client ack trust; no external effects"}
 (out/"results.json").write_text(json.dumps(summary,indent=2)+"\n")
 print("RESULT",json.dumps(summary),flush=True)
 for f in out.glob("*.db"):f.unlink()
if __name__=="__main__":
 if len(sys.argv)==5 and sys.argv[1]=="--worker":
  c=open_db(sys.argv[2]);kind,phase=sys.argv[3:]
  if kind=="write":perform(c,1,KEY,1,1,0,9,phase)
  else:ack(c,1,KEY,1,1,phase)
 elif len(sys.argv)==4 and sys.argv[1]=="--race":
  c=open_db(sys.argv[2]);print(json.dumps(perform(c,1,KEY,1,1,0,int(sys.argv[3]))))
 else:
  p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();main(pathlib.Path(a.out))
