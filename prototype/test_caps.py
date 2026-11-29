import hashlib, pathlib, sys, tempfile, subprocess, sqlite3
exe=str(pathlib.Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as d:
    db=d+"/cap.db"
    def call(*a,ok=True):
        p=subprocess.run([exe,db,*map(str,a)],capture_output=True,text=True,timeout=15)
        assert (p.returncode==0)==ok,(a[0],p.returncode,p.stderr)
        return p.stdout.strip()
    def head(): return tuple(map(int,call("head").split("|")))
    def ck(n): print("PASS",n,flush=True)
    call("init");call("put",0,1,"text","a",2,"int","4")
    g,r=head()
    root=call("admin-issue",1,15); other=call("admin-issue",1,1); two=call("admin-issue",2,2)
    assert len(root)==64 and root!=other; ck("distinct opaque handles")
    call("cap-read","0"*64,1,ok=False);call("cap-read","bad",1,ok=False);call("cap-read",root,2,ok=False);ck("unknown malformed and wrong-object handles denied")
    assert call("cap-read",root,1)=="text|61";ck("authorized read")
    child=call("cap-delegate",root,11); grand=call("cap-delegate",child,1)
    call("cap-delegate",child,15,ok=False);call("cap-delegate",grand,1,ok=False);ck("attenuation and delegation bit")
    call("cap-put",g,1,"text","b",grand,ok=False);assert head()==(g,r);ck("read only cannot write")
    call("cap-put",g,1,"text","b",child,2,"int","5",root,ok=False);assert head()==(g,r);assert call("cap-read",root,1)=="text|61";ck("atomic mixed-authority denial")
    call("cap-put",g,1,"text","b",child,2,"int","5",two);g2,r2=head();assert g2==g+1;ck("authorized multi-object commit")
    assert call("cap-history",root,1,r)=="text|61";call("cap-history",child,1,r,ok=False);ck("historical right separate")
    call("admin-revoke",root);call("cap-read",child,1,ok=False);call("cap-read",grand,1,ok=False);call("cap-delegate",child,1,ok=False);assert call("cap-read",other,1)=="text|62";ck("cascade and independent grant")
    call("cap-put",g2,1,"text","c",child,ok=False);assert head()==(g2,r2);ck("revocation checked at commit")
    call("checkout",g2,r);g3,_=head();call("cap-read",root,1,ok=False);call("cap-history",root,1,r,ok=False);assert call("cap-read",other,1)=="text|61";ck("checkout cannot resurrect rights")
    call("init");call("cap-read",grand,1,ok=False);ck("revocation durable across reopen")
    for i in range(16):
        t=call("admin-issue",1,2);g0,_=head()
        w=subprocess.Popen([exe,db,"cap-put",str(g0),"1","text","race",t],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        v=subprocess.Popen([exe,db,"admin-revoke",t],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        w.communicate(timeout=15);v.communicate(timeout=15);assert v.returncode==0 and w.returncode in (0,1)
        with sqlite3.connect(db) as c:
            events=[x[0] for x in c.execute("SELECT e.action FROM authority_events e JOIN caps c ON e.cap_id=c.id WHERE c.token=? ORDER BY e.seq",(hashlib.sha256(t.encode()).hexdigest(),))]
        assert events==(["write","revoke"] if w.returncode==0 else ["revoke"]),events
        assert head()[0]==g0+(w.returncode==0)
    ck("16 revoke/write races serialized")
    with sqlite3.connect(db) as c:
        assert [x[1] for x in c.execute("PRAGMA table_info(authority_events)")]==["seq","action","cap_id"]
        assert all(isinstance(x[0],int) for x in c.execute("SELECT cap_id FROM authority_events"))
    ck("audit references non-secret numeric identifiers")
    t=call("admin-issue",2,2); g0,_=head()
    call("checkout",g0,1);g0,_=head()
    call("cap-put",g0,2,"int","123",t,ok=False);assert head()==(g0,1)
    ck("write grant does not create absent object")
    assert call("integrity")=="ok";ck("database integrity")
print("16 tests PASS")
