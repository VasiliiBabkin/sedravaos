import pathlib,sys,subprocess,tempfile,sqlite3,os,signal,select,time
exe=str(pathlib.Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as d:
    db=d+"/objects.db"
    def call(*a,ok=True,path=db):
        p=subprocess.run([exe,path,*map(str,a)],capture_output=True,text=True,timeout=15)
        assert p.returncode==(0 if ok else 1),(a[0],p.returncode,p.stderr[:200])
        return p.stdout.strip()
    def head():return tuple(map(int,call("head").split("|")))
    def ck(n):print("PASS",n,flush=True)
    missing=d+"/missing.db";call("head",ok=False,path=missing);assert not os.path.exists(missing);ck("missing database not created by read")
    call("init");call("put",0,1,"text","alpha",2,"int","0")
    link=d+"/link.db";os.symlink(db,link);call("head",ok=False,path=link);ck("final path symlink rejected")
    for i in range(40):
        gen,root=head();v="ack-"+str(i)
        p=subprocess.Popen([exe,db,"test-pause-after-commit",str(gen),"1","text",v,"2","int",str(i)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
        try:
            assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()=="COMMITTED"
            os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=10)
            assert p.returncode==-signal.SIGKILL
        finally:
            if p.poll() is None:os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=10)
        g,r=head();assert g==gen+1 and r!=root
        assert call("read",r,1)=="text|"+v.encode().hex().upper()
        assert call("read",r,2)=="int|"+str(i).encode().hex().upper()
    ck("40 confirmed commit process deaths preserved")
    assert call("integrity")=="ok";ck("integrity after acknowledged crashes")
    for i in range(20):
        g,r=head()
        p=subprocess.Popen([exe,db,"test-pause-put",str(g),"1","text","uncommitted"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        out,err=p.communicate(input="abort\n",timeout=10)
        assert p.returncode==1 and out.strip()=="STAGED" and head()==(g,r)
    ck("20 explicit rollbacks on connection drop")
    with sqlite3.connect(db) as c:
        assert c.execute("SELECT count(*) FROM versions").fetchone()==(82,)
    ck("no extra versions")
print("6 groups PASS")
