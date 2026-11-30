#!/usr/bin/env python3
"""SR-004A synthetic branch retention candidate, not an OS deletion service.
Retained state identities unchanged; permanent root tombstones and receipts;
no actual capabilities/erasure guarantee. SQLite DELETE/EXTRA. No real data.
"""
import argparse,json,os,pathlib,random,select,sqlite3,subprocess,sys,tempfile,time
def db(path):
 c=sqlite3.connect(path)
 assert c.execute("PRAGMA journal_mode=DELETE").fetchone()==("delete",)
 c.execute("PRAGMA synchronous=EXTRA");c.execute("PRAGMA foreign_keys=ON")
 assert c.execute("PRAGMA synchronous").fetchone()==(3,)
 return c
SCHEMA="""
CREATE TABLE root_ids(id INTEGER PRIMARY KEY AUTOINCREMENT, original_parent INTEGER REFERENCES root_ids(id));
CREATE TABLE roots(id INTEGER PRIMARY KEY REFERENCES root_ids(id), parent INTEGER REFERENCES roots(id) DEFERRABLE INITIALLY DEFERRED, depth INTEGER NOT NULL);
CREATE TABLE objects(id INTEGER PRIMARY KEY AUTOINCREMENT);
CREATE TABLE payload(v INTEGER PRIMARY KEY AUTOINCREMENT, k INTEGER NOT NULL REFERENCES objects(id), body BLOB NOT NULL);
CREATE TABLE delta(r INTEGER REFERENCES roots(id) DEFERRABLE INITIALLY DEFERRED,k INTEGER REFERENCES objects(id),v INTEGER REFERENCES payload(v),PRIMARY KEY(r,k)) WITHOUT ROWID;
CREATE TABLE live(g INTEGER NOT NULL,head INTEGER REFERENCES roots(id),epoch INTEGER NOT NULL);
CREATE TABLE pins(id INTEGER PRIMARY KEY REFERENCES roots(id));
CREATE TABLE receipts(id TEXT PRIMARY KEY, generation INTEGER NOT NULL,root_id INTEGER REFERENCES root_ids(id));
CREATE TABLE authority(id INTEGER PRIMARY KEY, revoked INTEGER NOT NULL CHECK(revoked IN(0,1)));
"""
def mapping(c,r):
 if not c.execute("SELECT 1 FROM roots WHERE id=?",(r,)).fetchone():raise ValueError("history unavailable")
 return dict(c.execute("""WITH RECURSIVE chain(id,d) AS (
 SELECT ?,0 UNION ALL SELECT roots.parent,chain.d+1 FROM chain JOIN roots ON roots.id=chain.id WHERE roots.depth>0),
 ranked AS (SELECT delta.k,delta.v,ROW_NUMBER() OVER(PARTITION BY delta.k ORDER BY chain.d) rn FROM chain JOIN delta ON delta.r=chain.id)
 SELECT k,v FROM ranked WHERE rn=1 AND v IS NOT NULL""",(r,)))
def full(c,r):
 m=mapping(c,r)
 return {k:c.execute("SELECT body FROM payload WHERE v=? AND k=?",(v,k)).fetchone()[0] for k,v in m.items()}
def state(c):return c.execute("SELECT g,head,epoch FROM live").fetchone()
def counts(c):return {t:c.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("root_ids","roots","objects","payload","delta","receipts")}
def build(path):
 c=db(path);c.executescript(SCHEMA)
 c.execute("INSERT INTO root_ids DEFAULT VALUES");c.execute("INSERT INTO roots VALUES(1,NULL,0)")
 c.executemany("INSERT INTO objects(id) VALUES(?)",[(k,) for k in range(1,1025)])
 c.executemany("INSERT INTO payload(k,body) VALUES(?,?)",[(k,f"initial-{k}".encode()) for k in range(1,1025)])
 c.execute("INSERT INTO delta SELECT 1,k,v FROM payload")
 c.execute("INSERT INTO live VALUES(0,1,0)");c.execute("INSERT INTO authority VALUES(1,0),(2,1)");c.commit()
 states={1:full(c,1)};rng=random.Random(3471);next_id=1024
 for t in range(1,241):
  g,head,epoch=state(c);parent=head
  # Deep lineage, then several forks from earlier deep roots.
  if t in (130,170,205,225):parent=t-55
  c.execute("BEGIN IMMEDIATE")
  c.execute("INSERT INTO root_ids(original_parent) VALUES(?)",(parent,));r=c.execute("SELECT last_insert_rowid()").fetchone()[0]
  prior=mapping(c,parent);expected=states[parent].copy();changes={}
  dep=c.execute("SELECT depth FROM roots WHERE id=?",(parent,)).fetchone()[0]+1
  for k in rng.sample(sorted(expected),4):
   raw=(f"t={t};k={k};".encode()+bytes([t%251])*((t%7)*64))
   v=c.execute("INSERT INTO payload(k,body) VALUES(?,?)",(k,raw)).lastrowid
   expected[k]=raw;changes[k]=v
  if t%3==0:
   next_id+=1;k=next_id;c.execute("INSERT INTO objects(id) VALUES(?)",(k,))
   raw=f"new-{k}".encode();v=c.execute("INSERT INTO payload(k,body) VALUES(?,?)",(k,raw)).lastrowid
   expected[k]=raw;changes[k]=v
  if t%5==0:
   k=min(expected);del expected[k];changes[k]=None
  if dep>=32:
   prior.update(changes);rows=[(r,k,v) for k,v in prior.items() if v is not None];dep=0
  else:rows=[(r,k,v) for k,v in changes.items()]
  c.execute("INSERT INTO roots VALUES(?,?,?)",(r,parent,dep));c.executemany("INSERT INTO delta VALUES(?,?,?)",rows)
  c.execute("UPDATE live SET g=?,head=?",(g+1,r));c.execute("INSERT INTO receipts VALUES(?,?,?)",(f"req-{t}",g+1,r))
  c.commit();states[r]=expected
  assert full(c,r)==expected
 # pin one old root and two branch ancestors; keep latest 8 separately
 c.executemany("INSERT INTO pins VALUES(?)",[(1,),(75,),(131,),(171,)])
 c.execute("UPDATE live SET epoch=epoch+1");c.commit()
 assert c.execute("PRAGMA integrity_check").fetchone()==("ok",)
 c.close();return states
def choose(c):
 g,head,epoch=state(c)
 keep={head}|{x[0] for x in c.execute("SELECT id FROM pins")}|{x[0] for x in c.execute("SELECT id FROM roots ORDER BY id DESC LIMIT 8")}
 return (g,head,epoch),sorted(keep)
def compact(c,expected,keep,mode,barrier=None):
 c.execute("BEGIN IMMEDIATE")
 try:
  if state(c)!=expected:raise ValueError("stale retention plan")
  mandatory={expected[1]}|{x[0] for x in c.execute("SELECT id FROM pins")}
  if not mandatory.issubset(keep):raise ValueError("cannot remove head or pinned state")
  old={r:mapping(c,r) for r in keep};before=counts(c)
  all_ids={x[0]:x[1] for x in c.execute("SELECT id,original_parent FROM root_ids")}
  retained=set(keep)
  c.execute("DELETE FROM delta")
  c.execute("UPDATE roots SET parent=NULL,depth=0")
  c.executemany("DELETE FROM roots WHERE id=?",[(r,) for r in all_ids if r not in retained])
  deps={}
  for r in keep:
   parent=all_ids[r]
   while parent is not None and parent not in retained:parent=all_ids[parent]
   depth=0 if parent is None else deps[parent]+1
   cur=old[r]
   if mode=="flat" or parent is None or depth>=32:
    rows=[(r,k,v) for k,v in cur.items()];depth=0
   else:
    prev=old[parent]
    rows=[(r,k,cur.get(k)) for k in cur.keys()|prev.keys() if cur.get(k)!=prev.get(k)]
   c.execute("UPDATE roots SET parent=?,depth=? WHERE id=?",(parent,depth,r));c.executemany("INSERT INTO delta VALUES(?,?,?)",rows);deps[r]=depth
  c.execute("DELETE FROM payload WHERE v NOT IN (SELECT v FROM delta WHERE v IS NOT NULL)")
  c.execute("UPDATE live SET epoch=epoch+1")
  for r in keep:assert mapping(c,r)==old[r]
  assert c.execute("PRAGMA foreign_key_check").fetchall()==[]
  if barrier=="before":print("BEFORE_COMMIT",flush=True);sys.stdin.readline()
  c.commit()
  if barrier=="after":print("AFTER_COMMIT",flush=True);sys.stdin.readline()
  return before,counts(c)
 except BaseException:
  c.rollback();raise
def verify(c,states,keep):
 assert state(c)[0:2]==(240,241)
 assert c.execute("SELECT id,revoked FROM authority ORDER BY id").fetchall()==[(1,0),(2,1)]
 assert c.execute("SELECT count(*) FROM receipts").fetchone()==(240,)
 assert c.execute("SELECT generation,root_id FROM receipts WHERE id='req-50'").fetchone()==(50,51)
 assert c.execute("SELECT count(*) FROM root_ids").fetchone()==(241,)
 assert c.execute("SELECT count(*) FROM objects").fetchone()==(1104,)
 for r in keep:assert full(c,r)==states[r]
 removed=set(states)-set(keep)
 for r in removed:
  try:mapping(c,r)
  except ValueError:pass
  else:raise AssertionError("removed root readable")
 assert c.execute("SELECT count(*) FROM payload WHERE v NOT IN(SELECT v FROM delta WHERE v IS NOT NULL)").fetchone()==(0,)
 assert c.execute("PRAGMA integrity_check").fetchone()==("ok",)
 assert c.execute("PRAGMA foreign_key_check").fetchall()==[]
 return sum(len(states[r]) for r in keep),len(removed)
def copy(src,dst):
 a=db(src);b=db(dst);a.backup(b);b.close();a.close()
def main(out):
 out.mkdir(mode=0o700,exist_ok=False)
 base=out/"base.db";states=build(base);c=db(base);plan,keep=choose(c);old=counts(c);c.close()
 print("BASE",old,"KEEP",keep,flush=True)
 rec=[]
 for mode in ("flat","rebase"):
  path=out/(mode+".db");copy(base,path);c=db(path);size=path.stat().st_size
  # Plan invalidation, pin protection, never alter on denied request.
  try:compact(c,(plan[0],plan[1],plan[2]-1),keep,mode)
  except ValueError:pass
  else:raise AssertionError("stale accepted")
  try:compact(c,plan,[r for r in keep if r!=1],mode)
  except ValueError:pass
  else:raise AssertionError("pin removed")
  assert counts(c)==old and state(c)==plan
  start=time.perf_counter();before,after=compact(c,plan,keep,mode);elapsed=time.perf_counter()-start
  checks,removed=verify(c,states,keep)
  free=c.execute("PRAGMA freelist_count").fetchone()[0];logical_bytes=path.stat().st_size
  c.execute("VACUUM");c.close();c=db(path);verify(c,states,keep);c.close()
  rec.append(dict(model=mode,before=before,after=after,bytes_before=size,bytes_after_transaction=logical_bytes,bytes_after_vacuum=path.stat().st_size,free_pages_before_vacuum=free,compact_ms=round(elapsed*1000,3),retained_value_checks=checks,unavailable_roots=removed))
  print("RESULT",json.dumps(rec[-1]),flush=True)
 for phase in ("before","after"):
  path=out/(phase+".db");copy(base,path)
  p=subprocess.Popen([sys.executable,__file__,"--worker",str(path),phase],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
  try:
   assert select.select([p.stdout],[],[],60)[0]
   assert p.stdout.readline().strip()==(phase.upper()+"_COMMIT").encode()
   assert p.poll() is None;p.kill();assert p.wait(timeout=10)==-9
  finally:
   if p.poll() is None:p.kill();p.wait(timeout=10)
   p.stdin.close();p.stdout.close();p.stderr.close()
  c=db(path)
  if phase=="before":
   assert state(c)==plan and counts(c)==old
   for r in states:assert full(c,r)==states[r]
  else:
   assert state(c)[2]==plan[2]+1;verify(c,states,keep)
  c.close();print("PASS killed "+phase+" commit",flush=True)
 (out/"results.json").write_text(json.dumps({"keep":keep,"records":rec,"crash":["before","after"],"checks":"all retained roots and removed-root refusals, authority/receipt invariants, stale and pin denial"},indent=2)+"\n")
 for p in out.glob("*.db"):p.unlink()
 print("SR_RETENTION_PASS",flush=True)
if __name__=="__main__":
 if len(sys.argv)==4 and sys.argv[1]=="--worker":
  c=db(sys.argv[2]);plan,keep=choose(c);compact(c,plan,keep,"rebase",sys.argv[3])
 else:
  p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();main(pathlib.Path(a.out))
