"""Typed ABI end-to-end tests. Run as root in disposable synthetic Linux lab."""
import os,sys,subprocess,tempfile,pathlib,pwd,grp,signal,select,socket,struct,sqlite3,concurrent.futures
exe=str(pathlib.Path(sys.argv[1]).resolve())
assert os.geteuid()==0
owner,guest,other=61021,61022,61023
for u in (owner,guest,other):
    for lookup in (pwd.getpwuid,grp.getgrgid):
        try:lookup(u);raise AssertionError("identity assigned")
        except KeyError:pass
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:assert os.stat("/proc/"+p).st_uid!=u
            except FileNotFoundError:pass
def identity(u):return dict(user=u,group=u,extra_groups=[],umask=0o077)
def ck(n):print("PASS",n,flush=True)
def u64(n):return struct.pack(">Q",n)
def read(obj,cap,root=None):return b"SDR1"+bytes([1 if root is None else 2])+u64(obj)+bytes.fromhex(cap)+(b"" if root is None else u64(root))
def write(rid,gen,*changes):
    out=b"SDR1\x03"+bytes.fromhex(rid)+u64(gen)+bytes([len(changes)])
    for obj,cap,ty,data in changes:out+=u64(obj)+bytes.fromhex(cap)+bytes([ty])+struct.pack(">I",len(data))+data
    return out
client=r"""
import socket,sys,struct
s=socket.socket(socket.AF_UNIX);s.settimeout(10)
try:
 s.connect(sys.argv[1]);b=sys.stdin.buffer.read();s.sendall(struct.pack('>I',len(b))+b)
 def exact(n):
  b=b''
  while len(b)<n:
   x=s.recv(n-len(b))
   if not x:raise EOFError()
   b+=x
  return b
 h=exact(5);n=struct.unpack('>I',h[1:])[0];assert n<=2000000;sys.stdout.buffer.write(h[:1]+exact(n))
except (OSError,EOFError):sys.exit(2)
"""
with tempfile.TemporaryDirectory(dir="/tmp") as d:
    os.chmod(d,0o755);private=d+"/db";public=d+"/ipc"
    for path,mode in [(private,0o700),(public,0o711)]:os.mkdir(path);os.chown(path,owner,owner);os.chmod(path,mode)
    db=private+"/data";sock=public+"/socket"
    def admin(*a):
        p=subprocess.run([exe,db,*map(str,a)],**identity(owner),capture_output=True,timeout=12)
        assert p.returncode==0,p.stderr;return p.stdout.decode().strip()
    def request(b,status=0,u=guest):
        p=subprocess.run([sys.executable,"-c",client,sock],input=b,**identity(u),capture_output=True,timeout=15)
        if status==255:assert p.returncode==2;return b""
        assert p.returncode==0 and p.stdout[:1]==bytes([status]),(p.returncode,p.stdout[:100],p.stderr[:100])
        if status:assert p.stdout==bytes([status])
        return p.stdout[1:]
    admin("init");admin("put",0,1,"text","alpha",2,"int","0")
    c1=admin("admin-issue",1,15);c2=admin("admin-issue",2,3)
    admin("admin-classify",2)
    def start(mode):
        p=subprocess.Popen([exe,db,mode,sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
        return p
    def stop(p):
        if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
        p.communicate(timeout=10);os.unlink(sock)
    p=start("broker")
    try:
        before=request(read(1,c1));admin("put",1,2,"int","1");after=request(read(1,c1))
        assert before[9:]==after[9:] and before[1:9]!=after[1:9]
        ck("baseline SDR1 reveals unrelated protected-object activity")
    finally:stop(p)
    p=start("broker-observe")
    try:
        ob=b"SDR1\x04"+u64(1)+bytes.fromhex(c1)
        expected=b"\x03\x01"+struct.pack(">I",5)+b"alpha"
        assert request(ob)==expected
        for g in range(2,18):
            admin("put",g,2,"int",str(g));assert request(ob)==expected
        ck("observer response invariant across 16 protected writes")
        request(ob,255,u=other);request(b"SDR1\x04"+u64(2)+bytes.fromhex(c2),3)
        ck("observer UID and confidential label enforced")
        for frame in [read(1,c1),read(1,c1,2),write("01"*32,18,(1,c1,1,b"x")),b"cap-read\n",b"effect-propose\n",b"flow-copy\n",b"cap-delegate\n",ob+b"x",ob[:-1]]:request(frame,1)
        assert admin("head").split("|")[0]=="18"
        ck("transactional and legacy protocols denied on observer endpoint")
        admin("admin-revoke",c1);request(ob,3);ck("revocation enforced")
        assert admin("integrity")=="ok";ck("integrity")
    finally:stop(p)
print("6 groups PASS")
