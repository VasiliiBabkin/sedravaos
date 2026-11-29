"""Persistent Unix broker paired benchmark; root harness, non-root broker/client.
Synthetic databases only. Client measures full socket round trips, not CLI spawn."""
import os,sys,pathlib,tempfile,pwd,grp,subprocess,select,signal,json,statistics
old,new=map(lambda p:str(pathlib.Path(p).resolve()),sys.argv[1:])
assert os.geteuid()==0
owner,guest=61051,61052
for u in (owner,guest):
 for lookup in (pwd.getpwuid,grp.getgrgid):
  try:lookup(u);raise AssertionError("identity assigned")
  except KeyError:pass
 for p in os.listdir("/proc"):
  if p.isdigit():
   try:assert os.stat("/proc/"+p).st_uid!=u
   except FileNotFoundError:pass
def identity(u):return dict(user=u,group=u,extra_groups=[],umask=0o077)
client=r"""
import socket,sys,struct,hashlib,time,json
path=sys.argv[1];cap=bytes.fromhex(sys.stdin.readline().strip())
def exchange(body):
 with socket.socket(socket.AF_UNIX) as s:
  s.settimeout(10);s.connect(path);s.sendall(struct.pack(">I",len(body))+body)
  def read(n):
   b=b""
   while len(b)<n:
    c=s.recv(n-len(b))
    if not c:raise EOFError()
    b+=c
   return b
  h=read(5);assert h[0]==0,h;n=struct.unpack(">I",h[1:])[0];assert n<=65550
  return read(n)
def u(n):return struct.pack(">Q",n)
read=b"SDR1\x01"+u(1)+cap
for _ in range(5):exchange(read)
g=1;times={k:[] for k in ("read","write_once","replay")}
for i in range(100):
 if i%5==0:
  body=b"SDR1\x03"+hashlib.sha256(str(i).encode()).digest()+u(g)+b"\x01"+u(1)+cap+b"\x02"+struct.pack(">I",8)+u(i)
  t=time.perf_counter_ns();result=exchange(body);times["write_once"].append((time.perf_counter_ns()-t)/1e6);g+=1;assert result==b"\x02"+u(g)
  t=time.perf_counter_ns();result=exchange(body);times["replay"].append((time.perf_counter_ns()-t)/1e6);assert result==b"\x02"+u(g)
 t=time.perf_counter_ns();result=exchange(read);times["read"].append((time.perf_counter_ns()-t)/1e6);assert result==b"\x01"+u(g)+b"\x02"+struct.pack(">I",8)+u(i-i%5)
print(json.dumps(times))
"""
with tempfile.TemporaryDirectory(dir="/tmp") as d:
 os.chmod(d,0o755)
 def measure(exe,n):
  sub=d+"/"+n;os.mkdir(sub);os.chmod(sub,0o755)
  for name,mode in (("db",0o700),("ipc",0o711)):
   path=sub+"/"+name;os.mkdir(path);os.chown(path,owner,owner);os.chmod(path,mode)
  db=sub+"/db/data";sock=sub+"/ipc/socket"
  def admin(*a):
   p=subprocess.run([exe,db,*map(str,a)],**identity(owner),capture_output=True,timeout=15)
   assert p.returncode==0,p.stderr[:120];return p.stdout.decode().strip()
  admin("init");admin("put",0,1,"int","0");cap=admin("admin-issue",1,3)
  p=subprocess.Popen([exe,db,"broker",sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  try:
   assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
   c=subprocess.run([sys.executable,"-c",client,sock],**identity(guest),input=(cap+"\n").encode(),capture_output=True,timeout=60)
   assert c.returncode==0,c.stderr[:150]
   assert admin("head").split("|")[0]=="21" and admin("integrity")=="ok"
   return json.loads(c.stdout)
  finally:
   if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
   p.communicate(timeout=10)
 results={n:{k:[] for k in ("read","write_once","replay")} for n in ("old","new")}
 for r in range(4):
  for name,exe in ([("old",old),("new",new)] if r%2==0 else [("new",new),("old",old)]):
   t=measure(exe,f"{r}-{name}")
   for k,v in t.items():results[name][k].extend(v)
   print(json.dumps({"round":r+1,"version":name,**{k:round(statistics.median(v),3) for k,v in t.items()}}),flush=True)
 for name,ops in results.items():
  for k,v in ops.items():print(json.dumps({"version":name,"operation":k,"n":len(v),"p50":round(statistics.median(v),3),"p95":round(statistics.quantiles(v,n=100,method="inclusive")[94],3)}),flush=True)
