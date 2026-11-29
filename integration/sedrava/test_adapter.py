"""Root harness only; broker and adapter run under distinct non-root UIDs."""
import os,sys,pathlib,tempfile,pwd,grp,subprocess,select,signal,hashlib,random,concurrent.futures
store,adapter=map(lambda x:str(pathlib.Path(x).resolve()),sys.argv[1:])
assert os.geteuid()==0
owner,guest=61031,61032
for u in (owner,guest):
    for lookup in (pwd.getpwuid,grp.getgrgid):
        try:lookup(u);raise AssertionError("identity assigned")
        except KeyError:pass
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:assert os.stat("/proc/"+p).st_uid!=u
            except FileNotFoundError:pass
def identity(u):return dict(user=u,group=u,extra_groups=[],umask=0o077)
def ck(n):print("PASS",n,flush=True)
with tempfile.TemporaryDirectory(dir="/tmp") as d:
    os.chmod(d,0o755)
    for name,mode in (("db",0o700),("ipc",0o711)):
        path=d+"/"+name;os.mkdir(path);os.chown(path,owner,owner);os.chmod(path,mode)
    db=d+"/db/data";sock=d+"/ipc/socket"
    def admin(*a):
        p=subprocess.run([store,db,*map(str,a)],**identity(owner),capture_output=True,timeout=12)
        assert p.returncode==0,p.stderr;return p.stdout.decode().strip()
    def action(a,cap,n,mode="once",obj=1,err=None):
        rid=hashlib.sha256(str(n).encode()).hexdigest()
        p=subprocess.run([adapter,sock,str(obj),a,mode],**identity(guest),input=(cap+"\n"+rid+"\n").encode(),capture_output=True,timeout=25)
        if err:assert p.returncode==1 and p.stderr.decode().strip()==err,(p.returncode,p.stderr)
        else:assert p.returncode==0,(p.returncode,p.stderr)
        return p.stdout.decode().strip()
    admin("init");admin("put",0,1,"int","0",2,"int","2147483648",3,"int","2147483647")
    cap=admin("admin-issue",1,3);readonly=admin("admin-issue",1,1);wide=admin("admin-issue",2,3);maximum=admin("admin-issue",3,3)
    p=subprocess.Popen([store,db,"broker",sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:
        assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
        action("decrement",cap,1,err="Rejected");assert admin("head").split("|")[0]=="1";ck("native invariant rejects before publication")
        assert action("increment",cap,2)=="COMMITTED|2|1";assert admin("read",admin("head").split("|")[1],1)=="int|31";ck("actual native action persists")
        assert action("increment",cap,3,"repeat")=="COMMITTED|3|2";assert admin("head").split("|")[0]=="3" and admin("read",admin("head").split("|")[1],1)=="int|32";ck("exact prepared-frame replay commits once")
        action("increment",readonly,4,err="NotConfirmed");assert admin("head").split("|")[0]=="3";ck("read-only capability cannot write")
        action("increment",wide,5,obj=2,err="Configuration");ck("int64 outside Sedrava int32 rejected")
        action("increment",maximum,9,obj=3,err="Rejected");assert admin("head").split("|")[0]=="3";ck("native int32 overflow rejected")
        action("unknown",cap,6,err="Rejected");assert admin("head").split("|")[0]=="3";ck("unknown action rejected by real runtime")
        assert action("reset",cap,7)=="COMMITTED|4|0";assert admin("read",admin("head").split("|")[1],1)=="int|30";ck("state restored through native action")
        rng=random.Random(20261129);value=0;generation=4
        for i in range(100):
            a=rng.choice(["increment","decrement","reset"])
            if a=="decrement" and value==0:
                action(a,cap,100+i,err="Rejected")
            else:
                value=0 if a=="reset" else value+(1 if a=="increment" else -1);generation+=1
                assert action(a,cap,100+i)==f"COMMITTED|{generation}|{value}"
            gg,rr=admin("head").split("|");assert int(gg)==generation and admin("read",rr,1)=="int|"+str(value).encode().hex().upper()
        ck("100 generated native actions match independent oracle")
        def competing(i):
            rid=hashlib.sha256(str(1000+i).encode()).hexdigest()
            q=subprocess.run([adapter,sock,"1","increment","once"],**identity(guest),input=(cap+"\n"+rid+"\n").encode(),capture_output=True,timeout=25)
            assert q.returncode==0 or (q.returncode==1 and q.stderr.strip()==b"NotConfirmed"),q.stderr
            return q.returncode==0
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            successes=sum(pool.map(competing,range(32)))
        assert 1<=successes<=32
        gg,rr=admin("head").split("|");assert int(gg)==generation+successes and admin("read",rr,1)=="int|"+str(value+successes).encode().hex().upper()
        print(f"PASS 32 concurrent actions; {successes} committed, {32-successes} not confirmed",flush=True)
        generation+=successes
        admin("admin-revoke",cap);action("increment",cap,8,err="NotConfirmed");assert int(admin("head").split("|")[0])==generation;ck("revocation enforced")
        assert admin("integrity")=="ok";ck("database integrity")
    finally:
        if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
        p.communicate(timeout=10)
    action("increment",readonly,10,err="Unknown");ck("disconnected broker gives unknown, not rollback")
print("13 groups PASS")
