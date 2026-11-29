"""R4-010: synthetic provenance, migration and atomicity tests."""
import sys,subprocess,tempfile,pathlib,sqlite3,select,signal,os
exe,old=map(lambda p:str(pathlib.Path(p).resolve()),sys.argv[1:])
with tempfile.TemporaryDirectory() as d:
 db=d+"/data"
 def call(*a,ok=True,binary=exe):
    p=subprocess.run([binary,db,*map(str,a)],capture_output=True,timeout=15)
    assert p.returncode==(0 if ok else 1),(a[0],p.returncode,p.stderr[:160]);return p.stdout.decode().strip()
 def ck(n):print("PASS",n,flush=True)
 def labels():
    with sqlite3.connect(db) as c:return {r[0] for r in c.execute("SELECT object_id FROM confidential")}
 def edges():
    with sqlite3.connect(db) as c:return set(c.execute("SELECT source,target FROM provenance"))
 call("init");call("put",0,1,"text","a",2,"text","b",3,"text","c",4,"text","d")
 caps={i:call("admin-issue",i,15) for i in range(1,5)}
 def copy(g,a,b,ok=True):return call("flow-copy",g,a,caps[a],b,caps[b],ok=ok)
 copy(1,1,2);copy(2,2,3);copy(3,3,1);assert edges()=={(1,2),(2,3),(3,1)}
 call("admin-classify",1);assert labels()=={1,2,3}
 for i in (1,2,3):call("cap-read",caps[i],i,ok=False);call("cap-history",caps[i],i,2,ok=False)
 assert call("cap-read",caps[4],4)=="text|64";ck("transitive historical protection and cycle termination")
 copy(4,3,4);assert labels()=={1,2,3,4};ck("new edge from protected source propagates")
 call("checkout",5,2);assert labels()=={1,2,3,4} and len(edges())==4;ck("checkout does not remove provenance")
 call("put",6,2,"text","replacement");assert labels()=={1,2,3,4};ck("trusted overwrite cannot erase monotone label")
 copy(5,4,1,ok=False);assert len(edges())==4;ck("failed copy adds no edge")
 call("integrity");ck("integrity")
 # Copy into an object that already has descendants, then classify via incoming edge.
 db=d+"/chain";call("init");call("put",0,1,"text","a",2,"text","b",3,"text","c")
 caps={i:call("admin-issue",i,15) for i in range(1,4)}
 copy(1,2,3);call("admin-classify",1);copy(2,1,2)
 assert labels()=={1,2,3};ck("new confidential dependency closes existing descendants")
 # Fill bounded graph using trusted fixtures, not thousands of real calls.
 db=d+"/quota";call("init");call("put",0,1,"text","a",2,"text","b",3,"text","c")
 caps={i:call("admin-issue",i,15) for i in range(1,4)}
 with sqlite3.connect(db) as c:
    c.executemany("INSERT INTO objects VALUES(?,'text')",[(i,) for i in range(4,70)])
    pairs=[(i,j) for i in range(4,70) for j in range(4,70) if i!=j][:4095]
    c.executemany("INSERT INTO provenance VALUES(?,?)",pairs+[(1,2)])
 copy(1,1,2);copy(2,1,3,ok=False);assert call("head").split("|")[0]=="2" and len(edges())==4096;ck("edge budget denies new edge but permits known edge")
 db=d+"/v4";call("init",binary=old);call("put",0,1,"text","old",2,"text","copy",binary=old)
 t=call("admin-issue",1,3,binary=old);u=call("admin-issue",2,3,binary=old)
 call("flow-copy",1,1,t,2,u,binary=old)
 call("admin-migrate-v4");assert labels()=={1,2} and edges()==set()
 assert call("read",3,2)=="text|6F6C64";call("cap-read",u,2,ok=False);call("head",binary=old,ok=False)
 ck("actual v4 migration quarantines unknown lineage without inventing edges")
 with sqlite3.connect(db) as c:c.execute("DROP TABLE provenance")
 call("init",ok=False);call("head",ok=False);ck("missing provenance cannot be silently recreated")
print("10 groups PASS")
