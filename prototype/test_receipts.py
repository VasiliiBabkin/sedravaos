import os,sys,sqlite3,subprocess,tempfile,pathlib,signal,select,concurrent.futures,hashlib
exe=str(pathlib.Path(sys.argv[1]).resolve())
def rid(n):return hashlib.sha256(str(n).encode()).hexdigest()
with tempfile.TemporaryDirectory() as d:
    db=d+"/db"
    def raw(*a,body=None):return subprocess.run([exe,db,*map(str,a)],input=body,capture_output=True,timeout=15)
    def call(*a,ok=True,body=None):
        p=raw(*a,body=body);assert p.returncode==(0 if ok else 1),(a[0],p.returncode,p.stderr[:160]);return p.stdout.decode().strip()
    def frame(*a):return ("cap-put-once\n"+"".join(str(x).encode().hex()+"\n" for x in a)).encode()
    def req(*a,ok=True):return call("request",body=frame(*a),ok=ok)
    def head():return tuple(map(int,call("head").split("|")))
    def count():
        with sqlite3.connect(db) as c:return c.execute("SELECT count(*) FROM receipts").fetchone()[0]
    def ck(n):print("PASS",n,flush=True)
    call("init");call("put",0,1,"text","a",2,"int","0")
    cap=call("admin-issue",1,15);two=call("admin-issue",2,2)
    a=(rid(1),1,1,"text","b",cap,2,"int","1",two)
    assert req(*a)=="COMMITTED|2";g,r=head();assert g==2 and count()==1;ck("atomic receipt and two-object commit")
    for _ in range(10):assert req(*a)=="COMMITTED|2"
    assert head()==(g,r) and count()==1;ck("replay never republishes")
    req(rid(1),1,1,"text","different",cap,2,"int","1",two,ok=False);assert head()==(g,r);ck("same id different body rejected")
    req(rid(2),2,1,"text","bad",two,ok=False);assert count()==1 and head()==(g,r);ck("denial leaves no receipt")
    b=(rid(2),2,1,"text","c",cap)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:assert list(pool.map(lambda _:req(*b),range(16)))==["COMMITTED|3"]*16
    assert head()[0]==3 and count()==2;ck("16 racing duplicate requests commit once")
    c=(rid(3),3,1,"text","d",cap,2,"int","2",two)
    p=subprocess.Popen([exe,db,"test-once-pause",*map(str,c)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:
        assert select.select([p.stdout],[],[],8)[0] and p.stdout.readline().strip()==b"STAGED"
        os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=8)
    finally:
        if p.poll() is None:os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=8)
    assert head()[0]==3 and count()==2;assert req(*c)=="COMMITTED|4";ck("kill before commit rolls back receipt and data")
    discarded=raw("request",body=frame(rid(4),4,1,"text","e",cap))
    assert discarded.returncode==0 and head()[0]==5
    assert req(rid(4),4,1,"text","e",cap)=="COMMITTED|5" and head()[0]==5;ck("discarded reply recovered after reopen")
    call("checkout",5,2);assert head()[0]==6;assert req(*a)=="COMMITTED|2" and head()[0]==6;ck("checkout cannot erase receipt")
    call("admin-revoke",cap);req(*a,ok=False);req(rid(4),4,1,"text","e",cap,ok=False);assert head()[0]==6;ck("revoked capability cannot retrieve old receipt")
    with sqlite3.connect(db) as c:
        assert c.execute("SELECT count(*) FROM receipts").fetchone()==(4,)
        assert c.execute("SELECT count(*) FROM versions").fetchone()==(8,)
        assert all(len(x[0])==64 and cap not in x[0] for x in c.execute("SELECT digest FROM receipts"))
    ck("no extra versions and no raw token in receipt")
    cap2=call("admin-issue",1,2)
    with sqlite3.connect(db) as c:c.executemany("INSERT INTO receipts VALUES(?,?,1)",[(rid(i),rid(i+10000)) for i in range(100,4192)])
    assert count()==4096
    req(rid(9000),6,1,"text","full",cap2,ok=False);assert head()[0]==6
    ck("receipt budget fail closed")
    assert call("integrity")=="ok";ck("integrity")
    # Synthetic v2 structure, no real deployed data or receipt history.
    old=d+"/v2"
    call("init") # existing v5 remains valid
    with sqlite3.connect(db) as src, sqlite3.connect(old) as dst:src.backup(dst)
    with sqlite3.connect(old) as c:c.execute("DROP TABLE receipts");c.execute("DROP TABLE confidential");c.execute("DROP TABLE provenance");c.execute("PRAGMA user_version=2")
    original=db;db=old
    call("head",ok=False);call("init",ok=False);call("admin-migrate-v2")
    assert head()[0]==6 and count()==0 and call("integrity")=="ok";call("admin-migrate-v2",ok=False)
    db=original
    ck("explicit v2 migration preserves data; repeat denied")
print("13 groups PASS")
