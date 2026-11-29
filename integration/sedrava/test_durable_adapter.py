"""Real Sedrava counter, durable private request slot, synthetic Linux-only harness."""
import os,sys,pathlib,tempfile,pwd,grp,subprocess,select,signal,hashlib,sqlite3
store,adapter=map(lambda x:str(pathlib.Path(x).resolve()),sys.argv[1:])
assert os.geteuid()==0
owner,guest=61041,61042
for u in (owner,guest):
    for lookup in (pwd.getpwuid,grp.getgrgid):
        try:lookup(u);raise AssertionError("identity assigned")
        except KeyError:pass
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:assert os.stat("/proc/"+p).st_uid!=u
            except FileNotFoundError:pass
def identity(u):return dict(user=u,group=u,extra_groups=[],umask=0o077)
def ck(s):print("PASS",s,flush=True)
with tempfile.TemporaryDirectory(dir="/tmp") as d:
    os.chmod(d,0o755)
    for name,mode,uid in (("db",0o700,owner),("ipc",0o711,owner),("slots",0o700,guest)):
        path=d+"/"+name;os.mkdir(path);os.chown(path,uid,uid);os.chmod(path,mode)
    db=d+"/db/data";sock=d+"/ipc/socket"
    def admin(*a):
        p=subprocess.run([store,db,*map(str,a)],**identity(owner),capture_output=True,timeout=12)
        assert p.returncode==0,p.stderr;return p.stdout.decode().strip()
    def slot(n):
        s=d+"/slots/"+str(n);os.mkdir(s,0o700);os.chown(s,guest,guest);return s
    def data(cap,n):return (cap+"\n"+hashlib.sha256(str(n).encode()).hexdigest()+"\n").encode()
    def invoke(s,mode,action="increment",cap=None,n=0,err=None):
        args=[adapter,sock,s,mode]+([] if mode=="recover" else ["1",action])
        p=subprocess.run(args,input=b"" if cap is None else data(cap,n),**identity(guest),capture_output=True,timeout=25)
        if err:assert p.returncode==1 and p.stderr.decode().strip()==err,(p.returncode,p.stderr)
        else:assert p.returncode==0,(p.returncode,p.stderr)
        return p.stdout.decode().strip()
    def state(g,v):
        gg,rr=admin("head").split("|");assert int(gg)==g and admin("read",rr,1)=="int|"+str(v).encode().hex().upper()
        print(f"STATE generation={g} count={v}",flush=True)
    def kill_at(s,mode,cap,n,marker):
        p=subprocess.Popen([adapter,sock,s,mode,"1","increment"],**identity(guest),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        try:
            p.stdin.write(data(cap,n));p.stdin.flush()
            assert select.select([p.stdout],[],[],15)[0] and p.stdout.readline().strip()==marker.encode(),p.poll()
            os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=8);assert p.returncode==-signal.SIGKILL
            print("SIGKILL after "+marker,flush=True)
        finally:
            if p.poll() is None:os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=8)
    def start():
        p=subprocess.Popen([store,db,"broker",sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
        return p
    def stop(p):
        if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
        p.communicate(timeout=10)
        if os.path.exists(sock):os.unlink(sock)
    admin("init");admin("put",0,1,"int","0");cap=admin("admin-issue",1,3)
    p=start()
    try:
        state(1,0);s=slot(0);invoke(s,"start","decrement",cap,0,err="Rejected");assert not os.path.exists(s+"/pending.bin");state(1,0);ck("Sedrava invariant rejects decrement at zero")
        s=slot(1);print(invoke(s,"start","increment",cap,1),flush=True);state(2,1);assert invoke(s,"recover")=="COMMITTED|2|1";state(2,1);ck("normal real program and exact replay")
        invoke(s,"start","increment",cap,2,err="PendingExists");state(2,1);ck("slot cannot be overwritten")
        s=slot(2);kill_at(s,"test-before",cap,2,"DURABLE_PENDING");state(2,1);assert invoke(s,"recover")=="COMMITTED|3|2";state(3,2);ck("process death before send recovered once")
        s=slot(3);kill_at(s,"test-after",cap,3,"SERVER_CONFIRMED");state(4,3)
        stop(p);p=start()
        assert invoke(s,"recover")=="COMMITTED|4|3";state(4,3);ck("client and broker restart no double increment")
        s=slot(4);kill_at(s,"test-before",cap,4,"DURABLE_PENDING");admin("put",4,1,"int","7");invoke(s,"recover",err="NotConfirmed");state(5,7);ck("stale pending action not recomputed")
        s=slot(5);kill_at(s,"test-before",cap,5,"DURABLE_PENDING");admin("admin-revoke",cap);invoke(s,"recover",err="NotConfirmed");state(5,7);ck("revocation blocks recovery")
        s=slot(6);f=pathlib.Path(s+"/pending.bin");f.write_bytes(b"partial");os.chown(f,guest,guest);os.chmod(f,0o600)
        invoke(s,"recover",err="Journal");invoke(s,"start","increment",cap,6,err="PendingExists");ck("partial journal quarantined")
        s=slot(7);os.symlink("/dev/null",s+"/pending.bin");invoke(s,"recover",err="Journal");ck("symlink refused")
        s=slot(8);os.chmod(s,0o755);invoke(s,"recover",err="Journal");ck("nonprivate slot refused")
        with sqlite3.connect(db) as c:assert c.execute("SELECT count(*) FROM receipts").fetchone()==(3,)
        assert admin("integrity")=="ok";ck("receipt count and integrity")
    finally:stop(p)
print("11 groups PASS")
