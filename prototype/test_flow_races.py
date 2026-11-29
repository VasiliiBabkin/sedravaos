"""Bounded races in separate synthetic stores; no real confidential data."""
import sys,subprocess,tempfile,pathlib,concurrent.futures,sqlite3,threading
exe=str(pathlib.Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as d:
 def call(db,*a,ok=True):
    p=subprocess.run([exe,db,*map(str,a)],capture_output=True,timeout=15)
    if ok is not None:assert p.returncode==(0 if ok else 1),(a[0],p.returncode,p.stderr[:120])
    else:assert p.returncode in (0,1)
    return p.returncode,p.stdout.decode().strip()
 def fixture(n,secret=False):
    db=d+"/"+str(n);call(db,"init");call(db,"put",0,1,"text","synthetic-secret",2,"text","public")
    a=call(db,"admin-issue",1,3)[1];b=call(db,"admin-issue",2,3)[1]
    if secret:call(db,"admin-classify",1)
    return db,a,b
 def pair(f,g):
    barrier=threading.Barrier(2)
    def run(fn):barrier.wait(timeout=5);return fn()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
      a=pool.submit(run,f);b=pool.submit(run,g);return a.result(),b.result()
 def labels(db):
    with sqlite3.connect(db) as c:return {r[0] for r in c.execute("SELECT object_id FROM confidential")}
 secret="text|"+"synthetic-secret".encode().hex().upper()
 for i in range(32):
    db,a,b=fixture(i,True)
    x,y=pair(lambda:call(db,"flow-copy",1,1,a,2,b),lambda:call(db,"cap-read",b,2,ok=None))
    assert y in ((0,"text|7075626C6963"),(1,"")),y
    assert labels(db)=={1,2};call(db,"cap-read",b,2,ok=False)
    assert call(db,"read",3,2)[1]==secret
 print("PASS 32 protected-copy versus read races",flush=True)
 counts={True:0,False:0}
 for i in range(32,64):
    db,a,b=fixture(i)
    pair(lambda:call(db,"flow-copy",1,1,a,2,b),lambda:call(db,"admin-classify",1))
    protected=2 in labels(db);counts[protected]+=1
    assert labels(db)==({1,2} if protected else {1})
    if protected:call(db,"cap-read",b,2,ok=False)
    else:assert call(db,"cap-read",b,2)[1]==secret
 print("PASS 32 classification versus copy races: protected="+str(counts[True])+", copy-before-classification="+str(counts[False]),flush=True)
 # Deliberate negative result: existing public copies do not retroactively inherit labels.
 db,a,b=fixture(64);call(db,"flow-copy",1,1,a,2,b);call(db,"admin-classify",1)
 assert call(db,"cap-read",b,2)[1]==secret and labels(db)=={1}
 print("KNOWN LIMIT reproduced: classification does not recall earlier public copies",flush=True)
 assert call(db,"integrity")[1]=="ok"
 print("PASS integrity; 3 groups PASS (one known-limit reproduction)",flush=True)
