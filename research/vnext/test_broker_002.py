"""Actual UID-checked Rust broker, disposable fixture databases only."""
import concurrent.futures as cf,json,os,pathlib,pwd,grp,select,socket,sqlite3,struct,subprocess,sys,tempfile,threading,time
OWNER,GUEST=61077,61078
def identity(uid):return dict(user=uid,group=uid,extra_groups=[],umask=0o077)
def u64(n):return struct.pack(">Q",n)
def exact(s,n):
 out=bytearray()
 while len(out)<n:
  b=s.recv(n-len(out))
  if not b:raise EOFError()
  out.extend(b)
 return bytes(out)
def exchange(sock,body):
 with socket.socket(socket.AF_UNIX) as s:
  s.settimeout(15);s.connect(sock);s.sendall(struct.pack(">I",len(body))+body)
  code,n=struct.unpack(">BI",exact(s,5));assert n<=1024
  raw=exact(s,n);assert s.recv(1)==b""
 return code,raw.hex()
def worker(sock):
 x=json.load(sys.stdin)
 bs=[bytes.fromhex(b) for b in x["bodies"]]
 at=x.get("at",0)
 if at:time.sleep(max(0,at-time.monotonic()))
 barrier=threading.Barrier(len(bs))
 def run(b):
  barrier.wait(timeout=10)
  try:return exchange(sock,b)
  except (EOFError,ConnectionResetError,BrokenPipeError):return [-1,""]
 with cf.ThreadPoolExecutor(max_workers=len(bs)) as e:
  print(json.dumps(list(e.map(run,bs))),flush=True)
def frame(op,s):return b"VNX1"+bytes([op])+bytes.fromhex(s)
def read(s,*ids):return frame(1,s)+bytes([len(ids)])+b"".join(u64(i) for i in ids)
def commit(s,t,changes):return frame(2,s)+bytes.fromhex(t)+bytes([len(changes)])+b"".join(u64(i)+struct.pack(">q",v) for i,v in changes)
def fixture(binary,fault,normal,phase=None):
 with tempfile.TemporaryDirectory(prefix="vnext002-db.") as d:
  os.chmod(d,0o755)
  for name,mode in (("db",0o700),("ipc",0o711)):
   p=pathlib.Path(d,name);p.mkdir();os.chown(p,OWNER,OWNER);p.chmod(mode)
  db=d+"/db/store";sock=d+"/ipc/sock"
  def admin(*args,b=binary,ok=True):
   r=subprocess.run([b,db,*map(str,args)],**identity(OWNER),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
   assert (r.returncode==0)==ok,(args[0],r.returncode,r.stderr[:200])
   return r.stdout.decode().strip()
  admin("init");admin("vnext-init");admin("put",0,1,"int",10,2,"int",20,3,"int",30,4,"int",40,5,"text","note")
  for i in (1,2,3):admin("vnext-admit",i)
  admin("vnext-admit",5,ok=False)
  caps={i:admin("admin-issue",i,15) for i in (1,2,3,4)}
  a=admin("vnext-session",caps[1],caps[2],caps[3])
  b=admin("vnext-session",caps[1],caps[2],caps[3])
  ro=admin("vnext-session",admin("admin-issue",1,1))
  child=admin("cap-delegate",caps[3],3);cs=admin("vnext-session",child)
  admin("vnext-session",caps[4],ok=False)
  admin("head",b=normal,ok=False);admin("init",b=normal,ok=False)
  initial=admin("head").split("|")
  def start(exe,phase=None):
   env={**os.environ}
   if phase:env["SEDRA_VNEXT_PAUSE"]=phase
   p=subprocess.Popen([exe,db,"broker",sock,str(GUEST)],**identity(OWNER),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env)
   assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline()==b"READY\n"
   return p
  def spawn(*bodies,uid=GUEST,at=0):
   p=subprocess.Popen([sys.executable,__file__,"worker",sock],**identity(uid),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={"PATH":"/usr/bin:/bin","PYTHONDONTWRITEBYTECODE":"1"})
   p.stdin.write(json.dumps({"bodies":[b.hex() for b in bodies],"at":at}).encode());p.stdin.close();p.stdin=None;return p
  def finish(p):
   o,e=p.communicate(timeout=25);assert p.returncode==0,e
   return [(code,bytes.fromhex(raw)) for code,raw in json.loads(o)]
  def exchange1(body,uid=GUEST):return finish(spawn(body,uid=uid))[0]
  def snapshot(s,*ids):
   code,raw=exchange1(read(s,*ids));assert code==0 and len(raw)==33+16*len(ids) and raw[32]==len(ids),(code,len(raw))
   rows={i:v for i,v in struct.iter_unpack(">Qq",raw[33:])}
   assert set(rows)==set(ids);return raw[:32].hex(),rows
  def set1(s,t,changes):return exchange1(commit(s,t,changes))
  def state():
   with sqlite3.connect(db) as c:
    rows=c.execute("SELECT e.object_id,CAST(v.payload AS INTEGER) FROM entries e JOIN versions v ON v.id=e.version WHERE e.root=(SELECT root FROM state) AND e.object_id<=4 ORDER BY e.object_id").fetchall()
    return dict(rows)
  p=start(fault if phase else binary,phase)
  q=None
  try:
   if phase:
    t,rows=snapshot(a,1,2);assert rows=={1:10,2:20}
    q=spawn(commit(a,t,[(1,11),(2,19)]))
    assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline()==(phase+"\n").encode()
    p.kill();p.wait(timeout=10);assert finish(q)==[(-1,b"")]
    expected={1:10,2:20,3:30,4:40} if phase=="BEFORE_COMMIT" else {1:11,2:19,3:30,4:40}
    assert state()==expected;assert admin("integrity")=="ok"
    os.unlink(sock);p=start(binary)
    assert snapshot(a,1,2)[1]=={i:expected[i] for i in (1,2)}
    assert set1(a,t,[(1,11),(2,19)])==(3,b"")
    print("PASS "+phase+" SIGKILL, whole state, volatile token lost, no receipt claim",flush=True);return
   assert exchange1(b"SDR1\x01"+u64(1)+bytes.fromhex(caps[1]))==(1,b"")
   assert exchange1(read(a,1),uid=OWNER)==(-1,b"")
   assert exchange1(read(a,4))==(3,b"")
   assert exchange1(read(a,1,1))==(1,b"")
   assert exchange1(read(a,*range(1,18)))==(1,b"")
   assert exchange1(read(a,1)+b"x")==(1,b"")
   print("PASS malformed, legacy ABI, peer UID, unadmitted object",flush=True)
   t1,r1=snapshot(a,1);t2,r2=snapshot(b,2);assert r1=={1:10} and r2=={2:20}
   at=time.monotonic()+.5
   x=spawn(commit(a,t1,[(1,11)]),at=at);y=spawn(commit(b,t2,[(2,21)]),at=at)
   assert finish(x)==[(0,b"")] and finish(y)==[(0,b"")]
   assert state()=={1:11,2:21,3:30,4:40}
   print("PASS simultaneous disjoint commits both succeed",flush=True)
   t1,_=snapshot(a,1);t2,_=snapshot(b,1)
   results=finish(spawn(commit(a,t1,[(1,12)]),commit(b,t2,[(1,13)])))
   assert sorted(code for code,_ in results)==[0,4]
   print("PASS same object conflict",flush=True)
   t1,_=snapshot(a,1,2);t2,_=snapshot(b,1,2)
   results=finish(spawn(commit(a,t1,[(1,0)]),commit(b,t2,[(2,0)])))
   assert sorted(code for code,_ in results)==[0,4]
   assert sum(v==0 for i,v in state().items() if i<=2)==1
   print("PASS read dependency write skew",flush=True)
   t,rows=snapshot(a,1,2);old=state()
   assert set1(b,t,[(1,8)])==(3,b"")
   assert set1(a,t,[(3,8)])==(3,b"")
   assert set1(a,t,[(1,8),(1,9)])==(1,b"")
   assert state()==old
   assert set1(a,t,[(1,17),(2,18)])==(0,b"")
   assert snapshot(b,1,2)[1]=={1:17,2:18}
   assert set1(a,t,[(1,17),(2,18)])==(3,b"")
   print("PASS atomic set, session binding, missing dependency, consumed handle",flush=True)
   # Race actual reads with atomic two-object updates, in independent processes.
   for i in range(6):
    t,old=snapshot(a,1,2);new={1:100+i,2:200+i}
    at=time.monotonic()+.25
    x=spawn(commit(a,t,list(new.items())),at=at);y=spawn(read(b,1,2),at=at)
    assert finish(x)==[(0,b"")]
    code,raw=finish(y)[0];assert code==0 and len(raw)==65 and raw[32]==2
    seen=dict(struct.iter_unpack(">Qq",raw[33:]))
    assert seen in (old,new),seen
    assert state()[1]==new[1] and state()[2]==new[2]
   print("PASS six mixed process races, no torn snapshot",flush=True)
   t,_=snapshot(ro,1);assert set1(ro,t,[(1,999)])==(3,b"")
   t,_=snapshot(cs,3);admin("admin-revoke",caps[3])
   assert set1(cs,t,[(3,999)])==(3,b"")
   assert exchange1(read(cs,3))==(3,b"")
   print("PASS read-only and ancestor revocation",flush=True)
   t,_=snapshot(a,1);t2,_=snapshot(b,1);assert set1(b,t2,[(1,19)])==(0,b"")
   admin("vnext-revoke-session",a)
   assert set1(a,t,[(1,20)])==(3,b"")
   assert exchange1(read(a,1))==(3,b"")
   print("PASS session revocation before stale conflict",flush=True)
   t,_=snapshot(b,1);g,root=admin("head").split("|")
   admin("checkout",g,initial[1]);g,_=admin("head").split("|");admin("checkout",g,root)
   assert set1(b,t,[(1,22)])==(4,b"")
   assert exchange1(read(a,1))==(3,b"")
   print("PASS checkout ABA, no authority resurrection",flush=True)
   t,_=snapshot(b,1,2);admin("admin-classify",2)
   assert set1(b,t,[(1,23)])==(3,b"")
   assert exchange1(read(b,1,2))==(3,b"")
   print("PASS classified dependency prevents whole commit",flush=True)
   t,rows=snapshot(b,1);head=admin("head");assert set1(b,t,[(1,rows[1])])==(0,b"");assert admin("head")==head
   print("PASS unchanged value creates no version/root",flush=True)
   count=0
   for _ in range(40):
    code,raw=exchange1(read(b,1))
    if code==3:break
    assert code==0;count+=1
   assert count<32 and count>0
   assert admin("integrity")=="ok"
   print("PASS bounded snapshot map, integrity and schema separation",flush=True)
  finally:
   if q and q.poll() is None:q.kill();q.wait(timeout=5)
   if p.poll() is None:p.kill();p.wait(timeout=10)
if __name__=="__main__":
 if sys.argv[1]=="worker":worker(sys.argv[2]);sys.exit()
 assert os.geteuid()==0
 for uid in (OWNER,GUEST):
  for lookup in (pwd.getpwuid,grp.getgrgid):
   try:lookup(uid);raise AssertionError("UID/GID in use")
   except KeyError:pass
  for p in pathlib.Path("/proc").iterdir():
   if p.name.isdigit():
    try:assert p.stat().st_uid!=uid
    except FileNotFoundError:pass
 for phase in (None,"BEFORE_COMMIT","AFTER_COMMIT"):fixture(*sys.argv[1:],phase)
