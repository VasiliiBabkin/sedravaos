import sys,subprocess,tempfile,pathlib,sqlite3
exe=str(pathlib.Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as d:
 db=d+"/db"
 def call(*a,ok=True,body=None):
    p=subprocess.run([exe,db,*map(str,a)],input=body,capture_output=True,timeout=15)
    assert p.returncode==(0 if ok else 1),(a[0],p.returncode,p.stderr[:200]);return p.stdout.decode().strip()
 def req(cmd,*args,ok=True):return call("request",body=(cmd+"\n"+"".join(str(x).encode().hex()+"\n" for x in args)).encode(),ok=ok)
 def head():return tuple(map(int,call("head").split("|")))
 def ck(n):print("PASS",n,flush=True)
 call("init");call("put",0,1,"text","secret",2,"text","public",3,"text","other",4,"int","42")
 a=call("admin-issue",1,15);b=call("admin-issue",2,15);c=call("admin-issue",3,15);i=call("admin-issue",4,15)
 call("admin-effect-init");call("admin-effect-policy",1);eid="a"*64;req("effect-propose",eid,1,a);call("admin-effect-approve",eid)
 assert req("cap-read",a,1)=="text|736563726574"
 call("admin-classify",1);call("admin-classify",1);req("cap-read",a,1,ok=False);req("cap-history",a,1,2,ok=False);ck("monotone classification blocks current and historical guest reads")
 req("cap-put",1,1,"text","bad",a,ok=False);req("cap-put-once","b"*64,1,1,"text","bad",a,ok=False);assert head()[0]==1;ck("guarded writes cannot bypass protected state")
 req("flow-copy",1,1,a,2,b);g,r=head();assert g==2 and call("read",r,2)=="text|736563726574";req("cap-read",b,2,ok=False);req("cap-history",b,2,2,ok=False);ck("copy propagates confidentiality to destination and all history")
 req("flow-copy",2,2,b,3,c);assert head()[0]==3;req("cap-read",c,3,ok=False);ck("transitive label propagation")
 req("flow-copy",3,1,a,4,i,ok=False);req("flow-copy",2,1,a,2,b,ok=False);req("flow-copy",3,1,b,2,b,ok=False);assert head()[0]==3;ck("wrong type stale generation wrong object rejected")
 call("checkout",3,2);req("cap-read",b,2,ok=False);req("cap-read",c,3,ok=False);ck("checkout does not downgrade labels")
 req("effect-propose","c"*64,1,a,ok=False);call("admin-effect-dispatch",eid,ok=False);assert call("admin-effect-status",eid)=="APPROVED";ck("protected object denies new effect and stale approved effect")
 call("admin-revoke",a);req("flow-copy",4,1,a,2,b,ok=False);assert head()[0]==4;ck("revocation blocks mediated copy")
 req("admin-classify",4,ok=False);assert req("cap-read",i,4)=="int|3432";ck("classification is administrative")
 with sqlite3.connect(db) as conn:assert conn.execute("SELECT object_id FROM confidential ORDER BY object_id").fetchall()==[(1,),(2,),(3,)]
 assert call("integrity")=="ok";ck("labels durable and database integrity")
 # A clean pre-extension v3 fixture: no protected data ever existed here.
 old=db;db=d+"/legacy"
 call("init");call("put",0,1,"text","public");legacy=call("admin-issue",1,3)
 with sqlite3.connect(db) as conn:conn.execute("DROP TABLE confidential");conn.execute("PRAGMA user_version=3")
 req("cap-read",legacy,1,ok=False);req("cap-put",1,1,"text","x",legacy,ok=False)
 call("init",ok=False);call("admin-migrate-v3",ok=False);ck("ambiguous v3 without labels refused; no silent repair")
 db=old
print("11 groups PASS")
