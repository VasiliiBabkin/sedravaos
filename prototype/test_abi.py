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
    admin("init");admin("put",0,1,"text","alpha",2,"int","-9")
    c1=admin("admin-issue",1,15);c2=admin("admin-issue",2,3)
    p=subprocess.Popen([exe,db,"broker",sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:
        assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
        def value(gen,ty,b):return b"\x01"+u64(gen)+bytes([ty])+struct.pack(">I",len(b))+b
        assert request(read(1,c1))==value(1,1,b"alpha");assert request(read(2,c2))==value(1,2,struct.pack(">q",-9));ck("typed read includes atomic generation")
        request(read(1,c1),255,u=other);request(read(2,c1),3);ck("peer and capability checked")
        body=write("01"*32,1,(1,c1,1,"\x00☃\n".encode()),(2,c2,2,struct.pack(">q",-(2**63))))
        assert request(body)==b"\x02"+u64(2);assert request(read(1,c1))==value(2,1,"\x00☃\n".encode());assert request(read(2,c2))==value(2,2,struct.pack(">q",-(2**63)));ck("typed multi-object write Unicode NUL int64")
        for _ in range(8):assert request(body)==b"\x02"+u64(2)
        assert admin("head").split("|")[0]=="2";ck("exact replays")
        request(write("01"*32,1,(1,c1,1,b"changed")),3);ck("different body not confirmed")
        assert request(read(1,c1,2))==value(2,1,b"alpha");request(read(2,c2,2),3);ck("history permission and current generation")
        for b in [b"SDR2\x01",b"SDR1\x99"]:request(b,2)
        for b in [b"SDR",b"SDR1",read(1,c1)[:-1],read(1,c1)+b"x",read(0,c1),read(2**63,c1),write("02"*32,2),write("02"*32,2,(1,c1,1,b"\xff")),write("02"*32,2,(1,c1,2,b"x")),write("02"*32,2,(1,c1,3,b"")),write("02"*32,2,(1,c1,1,b"x"),(1,c1,1,b"y")),write("02"*32,2,(1,c1,1,b"x"*65537))]:request(b,1)
        assert admin("head").split("|")[0]=="2";ck("version opcode and malformed frames fail closed")
        request(write("03"*32,1,(1,c1,1,b"stale")),3);request(write("03"*32,2,(1,c2,1,b"unauthorized")),3);ck("stale and unauthorized not confirmed")
        admin("admin-revoke",c1);request(body,3);request(read(1,c1),3);ck("revocation applies to receipts")
        admin("admin-classify",2);request(read(2,c2),3);request(write("04"*32,2,(2,c2,2,struct.pack(">q",7))),3);assert admin("head").split("|")[0]=="2";ck("SDR1 denies protected read and write")
        assert admin("integrity")=="ok";ck("integrity")
    finally:
        if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
        p.communicate(timeout=10)
print("11 groups PASS")
