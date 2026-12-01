#!/usr/bin/env python3
"""Real concurrent clients of a UID-checked broker; disposable databases only."""
import concurrent.futures as cf, hashlib,json,math,os,pathlib,pwd,grp,select,socket,sqlite3,struct,subprocess,sys,tempfile,threading,time
OWNER,GUEST=61077,61078
def identity(uid):return dict(user=uid,group=uid,extra_groups=[],umask=0o077)
def u64(n):return struct.pack(">Q",n)
def val(b):return struct.pack(">I",len(b))+b
def h(b):return hashlib.sha256(b).hexdigest()
def frame(op,doc,cap):return b"SDR1"+bytes([op])+u64(doc)+cap
def request(doc,cap,req,g,v,id,raw):
 parts=[(id+j,raw[o:o+65536]) for j,o in enumerate(range(0,len(raw),65536))]
 m=json.dumps({"schema":1,"bytes":len(raw),"sha256":h(raw),"segments":[{"id":str(k),"bytes":len(b),"sha256":h(b)} for k,b in parts]},separators=(",",":")).encode()
 return frame(6,doc,cap)+req+u64(g)+u64(v)+bytes([len(parts)])+b"".join(u64(k)+val(b) for k,b in parts)+val(m)
def verify_snapshot(raw,g,v,id,data):
 assert raw[:17]==b"\x04"+u64(g)+u64(v)
 mlen=int.from_bytes(raw[17:21],"big");m=json.loads(raw[21:21+mlen])
 parts=[(id+j,data[o:o+65536]) for j,o in enumerate(range(0,len(data),65536))]
 assert m=={"schema":1,"bytes":len(data),"sha256":h(data),"segments":[{"id":str(k),"bytes":len(b),"sha256":h(b)} for k,b in parts]}
 assert raw[21+mlen:]==bytes([len(parts)])+b"".join(u64(k)+val(b) for k,b in parts)

def exact(s,n):
 out=bytearray()
 while len(out)<n:
  b=s.recv(n-len(out))
  if not b:raise EOFError()
  out.extend(b)
 return bytes(out)
def exchange(sock,body):
 t=time.perf_counter_ns()
 with socket.socket(socket.AF_UNIX) as s:
  s.settimeout(30);s.connect(sock);s.sendall(val(body));code,n=struct.unpack(">BI",exact(s,5));assert n<=4300000;raw=exact(s,n);assert s.recv(1)==b""
 return code,raw,time.perf_counter_ns()-t
def stats(a):
 a=sorted(a);return {k:round(a[math.ceil(q*len(a))-1]/1e6,3) for k,q in (("p50",.5),("p95",.95),("p99",.99))}
def worker(sock,size,n,rounds,caps):
 # Separate capability per logical application, all run under one allowed UID.
 caps=list(map(bytes.fromhex,caps));g=0;versions=[0]*n
 results=[];read_times=[];write_times=[];conflict_times=[];receipt_times=[]
 with cf.ThreadPoolExecutor(max_workers=n) as pool:
  def race(bodies):
   barrier=threading.Barrier(n)
   def call(body):
    barrier.wait(timeout=10);return exchange(sock,body)
   t=time.perf_counter_ns()
   a=list(pool.map(call,bodies))
   return a,time.perf_counter_ns()-t
  for r in range(rounds):
   reqs=[hashlib.sha256(u64(r)+u64(i)).digest() for i in range(n)]
   data=[b"x"*(size-32)+u64(r).hex().encode()+u64(i).hex().encode() for i in range(n)]
   bodies=[request(i+1,caps[i],reqs[i],g,versions[i],1000+32*(r*n+i),data[i]) for i in range(n)]
   out,elapsed=race(bodies)
   good=[i for i,(code,raw,t) in enumerate(out) if code==0]
   assert len(good)==1 and all(code in (0,4) for code,_,_ in out),[(code,len(raw)) for code,raw,_ in out]
   i=good[0];code,raw,t=out[i];assert raw[0]==5 and len(raw)==17
   ng,v=struct.unpack(">QQ",raw[1:]);assert ng==g+1;g=ng;versions[i]=v
   write_times.append(t);conflict_times.extend(t for code,_,t in out if code==4)
   for j,(code,raw,_) in enumerate(out):
    if code==4:assert raw==b""
   receipt=exchange(sock,frame(7,i+1,caps[i])+reqs[i])[:2]
   assert receipt==(0,out[i][1])
   replay=exchange(sock,bodies[i]);assert replay[:2]==receipt
   loser=[j for j in range(n) if j!=i]
   for j in loser:assert exchange(sock,frame(7,j+1,caps[j])+reqs[j])[:2]==(3,b"")
   # Read winner simultaneously from all clients using its scoped capability.
   reads,read_elapsed=race([frame(5,i+1,caps[i])]*n)
   assert all(code==0 and raw[:17]==b"\x04"+u64(g)+u64(v) and raw==reads[0][1] for code,raw,t in reads)
   verify_snapshot(reads[0][1],g,v,1000+32*(r*n+i),data[i])
   read_times.extend(t for _,_,t in reads)
   results.append({"race_ns":elapsed,"read_race_ns":read_elapsed,"winner":i})
 return {"size":size,"rounds":rounds,"clients":n,"generation":g,"success":rounds,"conflicts":rounds*(n-1),"publish_ms":stats(write_times),"conflict_ms":stats(conflict_times) if conflict_times else None,"read_ms":stats(read_times),"race_ms":stats([r["race_ns"] for r in results]),"read_race_ms":stats([r["read_race_ns"] for r in results]),"winners":[r["winner"] for r in results]}
def trial(binary,journal,n,rounds,size):
 with tempfile.TemporaryDirectory(prefix="sr007.") as d:
  os.chmod(d,0o755)
  for name,mode in (("db",0o700),("ipc",0o711)):
   p=pathlib.Path(d,name);p.mkdir();os.chown(p,OWNER,OWNER);p.chmod(mode)
  db=d+"/db/data";sock=d+"/ipc/sock"
  def admin(*args):return subprocess.check_output([binary,db,*map(str,args)],**identity(OWNER),timeout=30).strip()
  admin("init")
  # Journal change performed as database owner; no production DB.
  actual=subprocess.check_output([sys.executable,"-I","-c","import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print(c.execute('PRAGMA journal_mode='+sys.argv[2]).fetchone()[0]); c.close()",db,journal],**identity(OWNER),timeout=30).decode().strip()
  assert actual==journal
  caps=[]
  for i in range(n):
   admin("admin-doc-namespace",i+1);caps.append(admin("admin-doc-issue",i+1,15).decode())
  proc=subprocess.Popen([binary,db,"broker",sock,str(GUEST)],**identity(OWNER),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
  try:
   assert select.select([proc.stdout],[],[],10)[0] and proc.stdout.readline()==b"READY\n"
   out=subprocess.check_output([sys.executable,"-I",__file__,"worker",sock,str(n),str(rounds),str(size)],input=json.dumps(caps).encode(),**identity(GUEST),timeout=180)
   result=json.loads(out)
   assert admin("head").decode().split("|")[0]==str(rounds)
   assert admin("integrity")==b"ok"
   with sqlite3.connect(db) as c:
    assert c.execute("SELECT count(*) FROM doc_receipts").fetchone()==(rounds,)
    assert c.execute("SELECT count(*) FROM doc_segments").fetchone()==(rounds*((size+65535)//65536),)
    assert c.execute("SELECT count(*) FROM roots").fetchone()==(rounds+1,)
    assert c.execute("PRAGMA journal_mode").fetchone()==(journal,)
    assert not c.execute("PRAGMA foreign_key_check").fetchall()
  finally:proc.kill();proc.wait(timeout=10)
  return {"binary":pathlib.Path(binary).name,"journal":journal,**result}
if __name__=="__main__":
 if sys.argv[1]=="worker":
  print(json.dumps(worker(sys.argv[2],int(sys.argv[5]),int(sys.argv[3]),int(sys.argv[4]),json.load(sys.stdin))));sys.exit()
 assert os.geteuid()==0
 for uid in (OWNER,GUEST):
  for lookup in (pwd.getpwuid,grp.getgrgid):
   try:lookup(uid);raise AssertionError("UID/GID in use")
   except KeyError:pass
  for p in pathlib.Path("/proc").iterdir():
   if p.name.isdigit():
    try:assert p.stat().st_uid!=uid
    except FileNotFoundError:pass
 for binary in sys.argv[1:]:
  for journal in ("delete","wal"):
   for size in (1024,1048576):
    for n in (1,4,8):
     print(json.dumps(trial(binary,journal,n,8,size)),flush=True)
