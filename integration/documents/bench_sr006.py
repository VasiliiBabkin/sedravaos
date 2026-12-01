#!/usr/bin/env python3
"""SR-006: bounded real-broker latency; root only for disposable UID separation."""
import hashlib,json,math,os,pathlib,pwd,grp,select,socket,sqlite3,struct,subprocess,sys,tempfile,time
owner,guest=61077,61078
def u64(n):return struct.pack(">Q",n)
def val(b):return struct.pack(">I",len(b))+b
def h(b):return hashlib.sha256(b).hexdigest()
def identity(uid):return dict(user=uid,group=uid,extra_groups=[],umask=0o077)
def exact(s,n):
 out=bytearray()
 while len(out)<n:
  b=s.recv(n-len(out))
  if not b:raise EOFError()
  out.extend(b)
 return bytes(out)
def frame(op,cap):return b"SDR1"+bytes([op])+u64(1)+cap
def worker(sock,cap,n,size):
 def exchange(body):
  t=time.perf_counter_ns()
  with socket.socket(socket.AF_UNIX) as s:
   s.settimeout(30);s.connect(sock);s.sendall(val(body));code,length=struct.unpack(">BI",exact(s,5));raw=exact(s,length);assert s.recv(1)==b""
  assert code==0,(code,body[4]);return raw,time.perf_counter_ns()-t
 g=v=0
 for i in range(n):
  raw=(b"x"* (size-16))+u64(i).hex().encode()
  parts=[(1000+i*32+j,raw[o:o+65536]) for j,o in enumerate(range(0,len(raw),65536))]
  m=json.dumps({"schema":1,"bytes":len(raw),"sha256":h(raw),"segments":[{"id":str(k),"bytes":len(b),"sha256":h(b)} for k,b in parts]},separators=(",",":")).encode()
  req=hashlib.sha256(u64(i)).digest()
  b=frame(6,cap)+req+u64(g)+u64(v)+bytes([len(parts)])+b"".join(u64(k)+val(p) for k,p in parts)+val(m)
  result,write=exchange(b);assert result[0]==5 and len(result)==17;ng,v=struct.unpack(">QQ",result[1:]);assert ng==g+1;g=ng
  response,read=exchange(frame(5,cap));assert response[:17]==b"\x04"+u64(g)+u64(v)
  p=17
  def get():
   nonlocal p
   z=struct.unpack_from(">I",response,p)[0];p+=4;b=response[p:p+z];p+=z;return b
  assert get()==m and response[p]==len(parts);p+=1
  for k,b in parts:
   assert response[p:p+8]==u64(k);p+=8;assert get()==b
  assert p==len(response)
  receipt,rec=exchange(frame(7,cap)+req);assert receipt==result
  print(json.dumps({"publish":write,"snapshot":read,"receipt":rec}),flush=True)
def stats(a):
 a=sorted(a);return {k:round(a[math.ceil(q*len(a))-1]/1e6,3) for k,q in (("p50",.5),("p95",.95),("p99",.99))}
def trial(store,size,n):
 with tempfile.TemporaryDirectory(prefix="sr006.") as d:
  os.chmod(d,0o755)
  for name,mode in (("db",0o700),("ipc",0o711)):
   p=pathlib.Path(d,name);p.mkdir();os.chown(p,owner,owner);p.chmod(mode)
  db=d+"/db/data";sock=d+"/ipc/sock"
  def admin(*args):
   return subprocess.check_output([store,db,*map(str,args)],**identity(owner),stderr=subprocess.DEVNULL,timeout=30).strip()
  admin("init");admin("admin-doc-namespace",1);cap=admin("admin-doc-issue",1,15)
  with sqlite3.connect(db) as con:
   journal=con.execute("PRAGMA journal_mode").fetchone()[0]
  with tempfile.TemporaryFile() as logs:
   proc=subprocess.Popen([store,db,"broker",sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=logs)
   try:
    assert select.select([proc.stdout],[],[],10)[0] and proc.stdout.readline()==b"READY\n"
    out=subprocess.check_output([sys.executable,"-I",__file__,"worker",sock,str(n),str(size)],input=cap,**identity(guest),timeout=180)
   finally:
    proc.kill();proc.wait(timeout=10)
   logs.seek(0); lines=logs.read().decode().splitlines()
  rows=[json.loads(line) for line in out.splitlines()];assert len(rows)==n
  stages={}
  op=None
  for line in lines:
   prefix,stage,ns=line.split();assert prefix=="SR006"
   if stage.startswith("ingress"):
    assert op is None;op=stage[-1];stage="ingress"
   assert op in ("5","6","7")
   stages.setdefault(op+"_"+stage,[]).append(int(ns))
   if stage=="egress":op=None
  assert op is None
  if stages:
   assert all(len(values)==n for values in stages.values()),[(k,len(v)) for k,v in stages.items()]
   for op in ("5","6","7"):
    assert all(op+"_"+stage in stages for stage in ("ingress","decode","open","begin","schema","egress"))
  assert admin("integrity")==b"ok"
  return {"size":size,"n":n,"journal":journal,"db_bytes":os.stat(db).st_size,"e2e_ms":{k:stats([r[k] for r in rows]) for k in rows[0]},"stages_ms":{k:stats(v) for k,v in sorted(stages.items())}}
if __name__=="__main__":
 if sys.argv[1]=="worker":
  worker(sys.argv[2],bytes.fromhex(sys.stdin.read()),int(sys.argv[3]),int(sys.argv[4]));sys.exit()
 assert os.geteuid()==0
 for uid in (owner,guest):
  for lookup in (pwd.getpwuid,grp.getgrgid):
   try:lookup(uid);raise AssertionError("UID/GID in use")
   except KeyError:pass
  for p in pathlib.Path("/proc").iterdir():
   if p.name.isdigit():
    try:assert p.stat().st_uid!=uid
    except FileNotFoundError:pass
 for binary in sys.argv[1:]:
  for size in (1024,65536,1048576):
   print(json.dumps({"binary":pathlib.Path(binary).name,**trial(binary,size,20)}),flush=True)
