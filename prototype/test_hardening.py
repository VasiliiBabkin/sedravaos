import hashlib, pathlib, sys, tempfile, subprocess, sqlite3, os
exe=str(pathlib.Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as d:
    db=d+"/test.db"
    def call(*args,ok=True,path=db,data=None):
        p=subprocess.run([exe,path,*map(str,args)],input=data,capture_output=True,timeout=15)
        assert p.returncode==(0 if ok else 1),(args[0],p.returncode,p.stderr[:120])
        return p.stdout.decode().strip()
    def ck(n):print("PASS",n,flush=True)
    def req(cmd,*a,ok=True):
        body=(cmd+"\n"+"".join(str(x).encode().hex()+"\n" for x in a)).encode()
        return call("request",data=body,ok=ok)
    call("init");call("put",0,1,"text","alpha")
    with sqlite3.connect(db) as c:
        assert c.execute("PRAGMA user_version").fetchone()==(2,)
        assert c.execute("PRAGMA application_id").fetchone()==(1396986447,)
    ck("schema identity")
    old=d+"/old.db"
    with sqlite3.connect(old) as c:c.execute("CREATE TABLE marker(x)")
    call("init",ok=False,path=old);call("head",ok=False,path=old)
    with sqlite3.connect(old) as c:assert c.execute("PRAGMA user_version").fetchone()==(0,) and c.execute("SELECT name FROM sqlite_master").fetchall()==[("marker",)]
    ck("unversioned DB rejected without migration")
    with sqlite3.connect(db) as c:c.execute("PRAGMA user_version=99")
    call("init",ok=False);call("head",ok=False)
    with sqlite3.connect(db) as c:c.execute("PRAGMA user_version=2")
    ck("future version rejected")
    root=call("admin-issue",1,15);digest=hashlib.sha256(root.encode()).hexdigest()
    with sqlite3.connect(db) as c:assert c.execute("SELECT token FROM caps").fetchall()==[(digest,)]
    assert root.encode() not in pathlib.Path(db).read_bytes()
    call("cap-read",digest,1,ok=False)
    ck("digest stored, not usable as bearer")
    assert req("cap-read",root,1)=="text|616C706861"
    t=req("cap-delegate",root,3);req("cap-put",1,1,"text","\n☃",t)
    assert req("cap-read",t,1)=="text|0AE29883"
    ck("pipe request read/write/delegate")
    for body in [b"head\n",b"admin-issue\n",b"put\n",b"cap-read\nzz\n",b"cap-read\nf\n",b"cap-read\nff\n",b"cap-read\n"+b"aa"*65537+b"\n",b"cap-read\n"+b"00\n"*131]:
        call("request",data=body,ok=False)
    ck("malformed or privileged pipe requests rejected")
    cur=root
    for depth in range(1,17):cur=req("cap-delegate",cur,15)
    assert req("cap-read",cur,1)=="text|0AE29883"
    req("cap-delegate",cur,15,ok=False)
    ck("depth 16 allowed, depth 17 denied")
    call("admin-revoke",root);req("cap-read",cur,1,ok=False)
    ck("deep descendant revocation")
    with sqlite3.connect(db) as c:
        n=c.execute("SELECT count(*) FROM caps").fetchone()[0]
        c.executemany("INSERT INTO caps(token,object_id,rights) VALUES(?,1,1)",[(hashlib.sha256(("fixture"+str(i)).encode()).hexdigest(),) for i in range(4095-n)])
    t=call("admin-issue",1,15)
    call("admin-issue",1,1,ok=False);req("cap-delegate",t,1,ok=False)
    call("admin-revoke",t);call("admin-issue",1,1,ok=False)
    with sqlite3.connect(db) as c:assert c.execute("SELECT count(*) FROM caps").fetchone()==(4096,)
    ck("total grant budget including revoked")
    assert call("integrity")=="ok";ck("integrity")
print("10 tests PASS")
