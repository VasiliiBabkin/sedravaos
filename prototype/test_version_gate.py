"""Exercise actual old executables against v5, only synthetic data."""
import sys,subprocess,tempfile,pathlib,sqlite3,hashlib,random
new,old2,old3,oldlabel=map(lambda p:str(pathlib.Path(p).resolve()),sys.argv[1:])
def run(exe,db,*a,ok=True):
 p=subprocess.run([exe,db,*map(str,a)],capture_output=True,timeout=15)
 assert p.returncode==(0 if ok else 1),(a[0],p.returncode,p.stderr[:150]);return p.stdout.decode().strip()
def ck(n):print("PASS",n,flush=True)
with tempfile.TemporaryDirectory() as d:
 db=d+"/db"
 def call(*a,ok=True):return run(new,db,*a,ok=ok)
 # Use a real R4-007 v3 binary, not a synthetic header edit.
 run(oldlabel,db,"init");run(oldlabel,db,"put",0,1,"text","private",2,"text","public",3,"text","third")
 cap=run(oldlabel,db,"admin-issue",1,15);b=run(oldlabel,db,"admin-issue",2,15);c=run(oldlabel,db,"admin-issue",3,15)
 run(oldlabel,db,"admin-classify",1)
 rid=hashlib.sha256(b"receipt").hexdigest()
 assert run(oldlabel,db,"cap-put-once",rid,1,2,"text","changed",b)=="COMMITTED|2"
 run(oldlabel,db,"admin-effect-init");eid="a"*64;run(oldlabel,db,"effect-propose",eid,2,b)
 run(oldlabel,db,"admin-effect-policy",1);run(oldlabel,db,"admin-effect-approve",eid)
 child=run(oldlabel,db,"cap-delegate",c,1);run(oldlabel,db,"admin-revoke",c)
 call("head",ok=False);call("init",ok=False);call("admin-migrate-v3")
 assert call("head").split("|")[0]=="2";call("cap-read",cap,1,ok=False)
 call("cap-put-once",rid,1,2,"text","changed",b,ok=False)
 assert call("read",3,2)=="text|6368616E676564"
 with sqlite3.connect(db) as x:assert x.execute("SELECT count(*) FROM receipts").fetchone()==(1,) and x.execute("SELECT count(*) FROM confidential").fetchone()==(3,)
 call("cap-read",child,3,ok=False);assert call("admin-effect-status",eid)=="APPROVED"
 ck("real v3 migration preserves records and quarantines unknown provenance")
 before=pathlib.Path(db).read_bytes()
 for old in (old2,old3,oldlabel):
  for a in (("init",),("head",),("read",2,1),("cap-read",cap,1),("cap-put",2,1,"text","bad",cap),("checkout",2,2)):
   run(old,db,*a,ok=False)
 assert pathlib.Path(db).read_bytes()==before;ck("three actual old binaries reject six operations without changing database")
 call("admin-migrate-v3",ok=False);call("init");call("cap-read",cap,1,ok=False);ck("repeat migration denied; init retains labels")
 with sqlite3.connect(db) as x:x.execute("DROP TABLE confidential")
 call("init",ok=False);call("head",ok=False);call("cap-read",cap,1,ok=False);call("admin-migrate-v3",ok=False)
 ck("missing label table cannot be recreated by init")
 db=d+"/v2";run(old2,db,"init");run(old2,db,"put",0,1,"int","42");t=run(old2,db,"admin-issue",1,3)
 call("admin-migrate-v2");call("cap-read",t,1,ok=False);assert call("read",2,1)=="int|3432";run(old2,db,"head",ok=False);ck("real v2 migration directly to v5 with quarantine")
 db=d+"/old-unlabelled";run(old3,db,"init");run(old3,db,"put",0,1,"text","x")
 call("admin-migrate-v3",ok=False);call("init",ok=False);ck("unlabelled v3 refused for offline review")
 db=d+"/oracle";call("init");call("put",0,1,"text","a",2,"text","b",3,"text","c",4,"text","d")
 caps={i:call("admin-issue",i,3) for i in range(1,5)}
 labels=set();edges=set();values={1:"a",2:"b",3:"c",4:"d"};roots={2:values.copy()};g=1
 rng=random.Random(20261129)
 for k in range(120):
  i,j=rng.sample(range(1,5),2);op=rng.choice(("classify","copy","checkout","write"))
  if op=="classify":call("admin-classify",i);labels.add(i)
  elif op=="copy":
   call("flow-copy",g,i,caps[i],j,caps[j]);g+=1;values[j]=values[i]
   edges.add((i,j))
   if i in labels:labels.add(j)
   roots[int(call("head").split("|")[1])]=values.copy()
  elif op=="checkout":
   root=rng.choice(list(roots));call("checkout",g,root);g+=1;values=roots[root].copy()
  else:
   value=str(k);call("cap-put",g,i,"text",value,caps[i],ok=i not in labels)
   if i not in labels:
    g+=1;values[i]=value;roots[int(call("head").split("|")[1])]=values.copy()
  while True:
   next_labels=labels|{v for u,v in edges if u in labels}
   if next_labels==labels:break
   labels=next_labels
  gg,rr=map(int,call("head").split("|"));assert gg==g
  with sqlite3.connect(db) as x:assert {r[0] for r in x.execute("SELECT object_id FROM confidential")}==labels
  for i in values:
   assert call("read",rr,i)=="text|"+values[i].encode().hex().upper()
   if i in labels:call("cap-read",caps[i],i,ok=False)
   else:assert call("cap-read",caps[i],i)=="text|"+values[i].encode().hex().upper()
 ck("120 seeded operations match independent label and data oracle")
 assert call("integrity")=="ok";ck("integrity")
print("8 groups PASS")
