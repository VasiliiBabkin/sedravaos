#!/usr/bin/env python3
"""Actual document broker crash/reopen at compile-time-only barriers.
Disposable private DB, separate synthetic non-root UIDs, root orchestration.
"""
import hashlib,json,os,pathlib,pwd,grp,select,signal,socket,sqlite3,struct,subprocess,sys,tempfile
normal,fault=map(lambda x:str(pathlib.Path(x).resolve()),sys.argv[1:])
assert os.geteuid()==0
owner,guest=61077,61078
for u in (owner,guest):
 for lookup in (pwd.getpwuid,grp.getgrgid):
  try:lookup(u);raise AssertionError("identity assigned")
  except KeyError:pass
 for p in pathlib.Path("/proc").iterdir():
  if p.name.isdigit():
   try:assert p.stat().st_uid!=u
   except FileNotFoundError:pass
def identity(u):return dict(user=u,group=u,extra_groups=[],umask=0o077)
def h(b):return hashlib.sha256(b).hexdigest()
def u64(n):return struct.pack(">Q",n)
def val(b):return struct.pack(">I",len(b))+b
worker=r'''
import sys,socket,struct
def exact(s,n):
 out=bytearray()
 while len(out)<n:
  b=s.recv(n-len(out))
  if not b:raise EOFError()
  out.extend(b)
 return bytes(out)
body=sys.stdin.buffer.read()
with socket.socket(socket.AF_UNIX) as s:
 s.settimeout(30);s.connect(sys.argv[1]);s.sendall(struct.pack(">I",len(body))+body)
 h=exact(s,5);sys.stdout.buffer.write(h+exact(s,struct.unpack(">I",h[1:])[0]))
'''
for phase in ("BEFORE_COMMIT","AFTER_COMMIT"):
 with tempfile.TemporaryDirectory(prefix="sedra-v6-crash.") as d:
  os.chmod(d,0o755)
  for n,m in (("db",0o700),("ipc",0o711)):
   p=pathlib.Path(d,n);p.mkdir();os.chown(p,owner,owner);p.chmod(m)
  db=d+"/db/data";sock=d+"/ipc/broker.sock"
  def admin(*args):
   return subprocess.check_output([normal,db,*map(str,args)],**identity(owner),timeout=20).decode().strip()
  def counts():
   with sqlite3.connect(db) as c:return tuple(c.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("doc_segments","doc_parts","doc_receipts","versions","roots"))
  admin("init");admin("admin-doc-namespace",1);cap=admin("admin-doc-issue",1,7)
  capbytes=bytes.fromhex(cap)
  def base(op):return b"SDR1"+bytes([op])+u64(1)+capbytes
  parts=[(100+i,bytes([65+i])*65536) for i in range(16)]
  raw=b"".join(v for _,v in parts)
  m=json.dumps({"schema":1,"bytes":len(raw),"sha256":h(raw),"segments":[{"id":str(i),"bytes":len(v),"sha256":h(v)} for i,v in parts]},separators=(",",":")).encode()
  req=bytes.fromhex("11"*32)
  pub=base(6)+req+u64(0)+u64(0)+bytes([16])+b"".join(u64(i)+val(p) for i,p in parts)+val(m)
  def start(exe,phase=None):
   env=os.environ.copy()
   if phase:env["SEDRA_TEST_DOC_PAUSE"]=phase
   else:env.pop("SEDRA_TEST_DOC_PAUSE",None)
   p=subprocess.Popen([exe,db,"broker",sock,str(guest)],**identity(owner),env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
   assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
   return p
  def exchange(b):
   p=subprocess.run([sys.executable,"-I","-c",worker,sock],input=b,**identity(guest),capture_output=True,timeout=40)
   assert p.returncode==0,p.stderr[:100]
   status,n=struct.unpack(">BI",p.stdout[:5]);assert len(p.stdout)==5+n
   return status,p.stdout[5:]
  p=start(fault,phase);client=None
  try:
   client=subprocess.Popen([sys.executable,"-I","-c",worker,sock],**identity(guest),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   # Send in a separate worker; 1 MiB request, broker consumes before barrier.
   client.stdin.write(pub);client.stdin.close();client.stdin=None
   assert select.select([p.stdout],[],[],30)[0] and p.stdout.readline().strip()==phase.encode()
   assert p.poll() is None;p.kill();assert p.wait(timeout=10)==-9
   out,err=client.communicate(timeout=10);assert client.returncode!=0 and not out
  finally:
   if p.poll() is None:p.kill();p.wait(timeout=10)
   p.stdin.close();p.stdout.close();p.stderr.close()
   if client is not None and client.poll() is None:client.kill();client.wait(timeout=10)
  pathlib.Path(sock).unlink()
  if phase=="BEFORE_COMMIT":
   assert admin("head")=="0|1" and counts()==(0,0,0,0,1)
  else:
   assert admin("head").startswith("1|") and counts()==(16,16,1,17,2)
  p=start(normal)
  try:
   r=exchange(base(7)+req)
   if phase=="BEFORE_COMMIT":assert r==(3,b"")
   else:assert r==(0,b"\x05"+u64(1)+u64(17))
   committed=exchange(pub);assert committed==(0,b"\x05"+u64(1)+u64(17))
   assert exchange(pub)==committed and exchange(base(7)+req)==committed
   st,b=exchange(base(5));assert st==0 and b[0]==4 and b[1:17]==u64(1)+u64(17)
   expected=b"\x04"+u64(1)+u64(17)+val(m)+bytes([16])+b"".join(u64(i)+val(v) for i,v in parts)
   assert b==expected and counts()==(16,16,1,17,2)
   assert admin("integrity")=="ok"
  finally:
   p.kill();p.wait(timeout=10);p.stdin.close();p.stdout.close();p.stderr.close()
  print("PASS",phase,"real broker SIGKILL; recovered exactly one complete 1048576-byte document and receipt",flush=True)
print("2 groups PASS",flush=True)
