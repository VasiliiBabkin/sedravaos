#!/usr/bin/env python3
"""SR-006A. Actual v5 broker, separate synthetic identities. Root fixture only."""
import os,sys,pathlib,subprocess,sqlite3,socket,struct,time,hashlib,json,tempfile,select,pwd,grp,statistics
def exact(s,n):
 b=bytearray()
 while len(b)<n:
  v=s.recv(n-len(b))
  if not v:raise EOFError()
  b.extend(v)
 return bytes(b)
def guest():
 sock=sys.argv[2];cap=bytes.fromhex(sys.stdin.readline().strip());g=int(sys.stdin.readline());N=int(sys.stdin.readline())
 def call(body):
  t=time.perf_counter_ns()
  with socket.socket(socket.AF_UNIX) as s:
   s.settimeout(20);s.connect(sock);connected=time.perf_counter_ns()
   s.sendall(struct.pack(">I",len(body))+body)
   status,n=struct.unpack(">BI",exact(s,5));raw=exact(s,n)
  assert status==0,status
  return raw,dict(client_ns=time.perf_counter_ns()-t,connect_ns=connected-t)
 rows=[]
 def read():
  raw,metric=call(b"SDR1\x01"+struct.pack(">Q",1)+cap)
  assert raw==b"\x01"+struct.pack(">QBI",g,2,8)+struct.pack(">q",v)
  rows.append(dict(op="read",**metric))
 v=0
 for i in range(32):
  read()
  req=hashlib.sha256(str(i).encode()).digest()
  b=b"SDR1\x03"+req+struct.pack(">QBQ",g,1,1)+cap+struct.pack(">BIq",2,8,i+1)
  raw,metric=call(b);g+=1;v=i+1
  assert raw==b"\x02"+struct.pack(">Q",g);rows.append(dict(op="write",**metric))
  raw,metric=call(b);assert raw==b"\x02"+struct.pack(">Q",g);rows.append(dict(op="replay",**metric))
  read()
 print(json.dumps(rows))
if len(sys.argv)>1 and sys.argv[1]=="--guest":guest();sys.exit()
normal,profile,shim,out=map(lambda x:pathlib.Path(x).resolve(),sys.argv[1:])
assert os.geteuid()==0
owner,client=61081,61082
for u in (owner,client):
 for lookup in (pwd.getpwuid,grp.getgrgid):
  try:lookup(u);raise AssertionError("identity assigned")
  except KeyError:pass
 for p in pathlib.Path("/proc").iterdir():
  if p.name.isdigit():
   try:assert p.stat().st_uid!=u
   except FileNotFoundError:pass
def identity(u):return dict(user=u,group=u,extra_groups=[],umask=0o077)
def run(n,mode,round_id):
 with tempfile.TemporaryDirectory() as d:
  os.chmod(d,0o755)
  for name,perm in (("db",0o700),("ipc",0o711)):
   p=pathlib.Path(d,name);p.mkdir();os.chown(p,owner,owner);p.chmod(perm)
  db=d+"/db/data";sock=d+"/ipc/broker.sock"
  def admin(*a):return subprocess.check_output([str(normal),db,*map(str,a)],**identity(owner),timeout=20).decode().strip()
  admin("init");g=0
  for i in range(1,n+1,32):
   admin("put",g,*[x for j in range(i,min(i+32,n+1)) for x in (j,"int","0")]);g+=1
  cap=admin("admin-issue",1,15)
  for _ in range(4):cap=admin("cap-delegate",cap,15)
  # Ensure exact profile and baseline receive same workloads, one actual guest process per trial.
  env=os.environ.copy()
  if mode=="profile":env["LD_PRELOAD"]=str(shim)
  with open(d+"/trace","w+") as trace:
   p=subprocess.Popen([str(profile if mode=="profile" else normal),db,"broker",sock,str(client)],**identity(owner),env=env,stdout=subprocess.PIPE,stderr=trace)
   try:
    assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
    r=subprocess.run([sys.executable,__file__,"--guest",sock],input=f"{cap}\n{g}\n{n}\n",text=True,capture_output=True,**identity(client),timeout=90)
    assert r.returncode==0,r.stderr[:300];rows=json.loads(r.stdout)
   finally:
    p.kill();p.wait(timeout=10);p.stdout.close()
   trace.seek(0);lines=trace.read().splitlines()
  assert admin("head").split("|")[0]==str(g+32) and admin("integrity")=="ok"
  with sqlite3.connect(db) as c:
   assert c.execute("SELECT count(*) FROM receipts").fetchone()==(32,)
   assert c.execute("PRAGMA journal_mode").fetchone()==("delete",)
  if mode=="profile":
   stages=[];current=None
   for line in lines:
    if line=="SR_BEGIN":assert current is None;current={}
    elif line=="SR_END":assert current is not None;stages.append(current);current=None
    elif line.startswith("SR ") and current is not None:
     _,key,value=line.split();current[key]=current.get(key,0)+int(value)
     if key=="sync":current["sync_calls"]=current.get("sync_calls",0)+1
   assert current is None and len(stages)==len(rows),(len(stages),len(rows))
   for row,stage in zip(rows,stages):
    assert "auth" in stage and "commit" in stage and "total" in stage
    if row["op"]=="write":assert stage.get("sync_calls",0)>0 and "history_sql" in stage
    row.update(stage)
  for r in rows:r.update(n=n,mode=mode,round=round_id)
  print("PASS",n,mode,round_id,len(rows),flush=True)
  return rows
allrows=[]
for n in (128,1024):
 for r in (1,2):
  for mode in (("normal","profile") if r==1 else ("profile","normal")):allrows.extend(run(n,mode,r))
out.write_text(json.dumps(allrows,separators=(",",":"))+"\n")
def med(x):return round(statistics.median(x)/1e6,4)
for n in (128,1024):
 for op in ("read","write","replay"):
  a=[x for x in allrows if x["n"]==n and x["op"]==op and x["mode"]=="normal"];b=[x for x in allrows if x["n"]==n and x["op"]==op and x["mode"]=="profile"]
  keys=["client_ns","connect_ns","peer","ingress","decode","prepare","fingerprint","open","setup","auth","read_sql","history_sql","receipt_lookup","receipt_insert","commit","sync","encode","response","total"]
  print("SUMMARY",json.dumps(dict(n=n,op=op,baseline_p50=med([x["client_ns"] for x in a]),profile={k:med([x.get(k,0) for x in b]) for k in keys},sync_fraction_p50=round(statistics.median(x.get("sync",0)/x["client_ns"] for x in b)*100,2),sync_calls=sorted(set(x.get("sync_calls",0) for x in b)))),flush=True)
print("PROFILE_PASS",len(allrows),flush=True)
