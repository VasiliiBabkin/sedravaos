"""Root-only synthetic Linux test with three transient numeric identities."""
import os,sys,subprocess,tempfile,pathlib,signal,select,struct,time,pwd,grp,concurrent.futures
exe=str(pathlib.Path(sys.argv[1]).resolve())
assert os.geteuid()==0
for u in [61001,61002,61003]:
    try:pwd.getpwuid(u);raise AssertionError("UID assigned")
    except KeyError:pass
    try:grp.getgrgid(u);raise AssertionError("GID assigned")
    except KeyError:pass
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:assert os.stat("/proc/"+p).st_uid!=u
            except FileNotFoundError:pass
owner,guest,other=61001,61002,61003
def identity(u):return dict(user=u,group=u,extra_groups=[],umask=0o077)
def run(u,*args,data=None):return subprocess.run(args,input=data,capture_output=True,timeout=12,**identity(u))
def call(*args,ok=True):
    p=run(owner,exe,db,*map(str,args));assert p.returncode==(0 if ok else 1),(args[0],p.returncode,p.stderr[:160]);return p.stdout.decode().strip()
def ck(name):print("PASS",name,flush=True)
client=r"""
import socket,sys,struct
s=socket.socket(socket.AF_UNIX);s.settimeout(9)
try:
 s.connect(sys.argv[1]);s.sendall(sys.stdin.buffer.read());s.shutdown(socket.SHUT_WR)
 def exact(n):
  b=b''
  while len(b)<n:
   x=s.recv(n-len(b))
   if not x:raise EOFError()
   b+=x
  return b
 h=exact(5);status=h[0];size=struct.unpack('>I',h[1:])[0];sys.stdout.buffer.write(exact(size));sys.exit(status)
except (OSError,EOFError) as e:print(str(e),file=sys.stderr);sys.exit(2)
"""
def wire(cmd,*args):
    b=(cmd+"\n"+"".join(str(x).encode().hex()+"\n" for x in args)).encode();return struct.pack(">I",len(b))+b
def raw(u,b):return run(u,sys.executable,"-c",client,sock,data=b)
def req(cmd,*args,code=0,u=guest):
    p=raw(u,wire(cmd,*args));assert p.returncode==code,(cmd,p.returncode,p.stderr[:160]);return p.stdout.decode().strip()
with tempfile.TemporaryDirectory(dir="/tmp") as d:
    os.chmod(d,0o755)
    private=d+"/db";public=d+"/ipc";os.mkdir(private);os.mkdir(public)
    for x,m in ((private,0o700),(public,0o711)):os.chown(x,owner,owner);os.chmod(x,m)
    db=private+"/data.db";sock=public+"/broker.sock"
    call("init");call("put",0,1,"text","alpha",2,"text","secret")
    cap=call("admin-issue",1,15);independent=call("admin-issue",1,1)
    def start():
        p=subprocess.Popen([exe,db,"broker",sock,str(guest)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True,**identity(owner))
        try:assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
        except BaseException:
            if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
            p.communicate(timeout=10);raise
        return p
    def stop(p):
        if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
        p.communicate(timeout=10)
        if os.path.exists(sock):os.unlink(sock)
    p=start()
    try:
        assert req("cap-read",cap,1)=="text|616C706861";ck("authorized peer read")
        req("cap-read",cap,1,code=2,u=other);ck("wrong UID denied even with valid capability")
        assert run(guest,exe,db,"read","2","1").returncode==1
        assert run(guest,exe,db,"admin-issue","1","15").returncode==1
        assert run(guest,sys.executable,"-c","import sys; open(sys.argv[1],'rb')",db).returncode!=0
        ck("guest direct database and admin bypass denied by Linux DAC")
        for cmd in ("head","put","admin-issue","checkout","test-pause-put","broker","integrity"):req(cmd,code=1)
        ck("administrative commands denied through protocol")
        req("cap-read",cap,2,code=1);req("cap-read","0"*64,1,code=1);ck("object scope and forged token denied")
        child=req("cap-delegate",cap,3);req("cap-delegate",child,15,code=1)
        req("cap-put",1,1,"text","beta",child);assert req("cap-read",cap,1)=="text|62657461";ck("delegated write")
        req("cap-put",2,1,"text","bad",child,2,"text","bad",child,code=1)
        assert call("head").split("|")[0]=="2";ck("mixed-authority rollback")
        req("cap-history",child,1,2,code=1);assert req("cap-history",cap,1,2)=="text|616C706861";ck("historical right required")
        call("admin-revoke",cap);req("cap-read",child,1,code=1);req("cap-put",2,1,"text","bad",child,code=1);assert req("cap-read",independent,1)=="text|62657461";ck("revocation observed by live broker")
        for b in [struct.pack(">I",0),struct.pack(">I",4300001),struct.pack(">I",10)+b"x",b"xx"]:assert raw(guest,b).returncode==2
        malformed=b"cap-read\nzz\n";assert raw(guest,struct.pack(">I",len(malformed))+malformed).returncode==1
        ck("invalid framing and encoding denied")
        slow=r"import socket,sys,time; s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1]);s.sendall(b'\x00');time.sleep(3);s.close()"
        q=subprocess.Popen([sys.executable,"-c",slow,sock],**identity(guest))
        try:
            time.sleep(.2);t=time.monotonic();assert req("cap-read",independent,1)=="text|62657461";assert time.monotonic()-t<4
        finally:q.wait(timeout=5)
        ck("stalled peer released and service recovers")
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(lambda _:req("cap-read",independent,1),range(64)))
        assert set(results)=={"text|62657461"};ck("64 concurrent client requests")
        assert call("integrity")=="ok";ck("database integrity")
    finally:stop(p)
    p=start()
    try:
        assert req("cap-read",independent,1)=="text|62657461";req("cap-read",child,1,code=1);ck("restart preserves authority and data")
        writer=call("admin-issue",1,3)
        args=("f"*64,2,1,"text","receipt",writer)
        body=wire("cap-put-once",*args)
        disconnect="import socket,sys;s=socket.socket(socket.AF_UNIX);s.connect(sys.argv[1]);s.sendall(sys.stdin.buffer.read());s.close()"
        result=run(guest,sys.executable,"-c",disconnect,sock,data=body);assert result.returncode==0
        deadline=time.monotonic()+5
        while call("head").split("|")[0]!="3":
            assert time.monotonic()<deadline,"request not committed"
            time.sleep(.05)
    finally:stop(p)
    p=start()
    try:
        assert req("cap-put-once",*args)=="COMMITTED|3"
        assert call("head").split("|")[0]=="3"
        assert req("cap-read",independent,1)=="text|72656365697074"
        ck("socket disconnected before response; replay after broker restart")
        call("admin-effect-init");eid="e"*64
        assert req("effect-propose",eid,1,independent)=="PROPOSED"
        req("effect-propose",eid,1,independent,code=2,u=other)
        req("effect-propose","d"*64,2,independent,code=1)
        for cmd in ("admin-effect-init","admin-effect-policy","admin-effect-approve","admin-effect-dispatch","admin-effect-status","test-effect-before","test-effect-after"):req(cmd,eid,code=1)
        assert call("admin-effect-status",eid)=="PROPOSED";ck("effect proposal only through authorized socket; admin controls denied")
        target=call("admin-issue",2,3);call("admin-classify",1)
        req("cap-read",independent,1,code=1);req("flow-copy",3,1,independent,2,target,code=2,u=other)
        req("flow-copy",3,1,independent,2,target);req("cap-read",target,2,code=1)
        assert call("head").split("|")[0]=="4";ck("mediated copy via socket propagates label and denies direct read")
    finally:stop(p)
print("17 groups PASS")
