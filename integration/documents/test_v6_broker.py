#!/usr/bin/env python3
"""Real v6 broker + actual pinned native DocumentStore client.
Synthetic data, separate non-root UIDs. No production DB or credentials.
"""
import hashlib,json,os,pathlib,pwd,grp,select,signal,sqlite3,struct,subprocess,sys,tempfile
store,client=map(lambda x:str(pathlib.Path(x).resolve()),sys.argv[1:])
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
def ck(s):print("PASS",s,flush=True)
def u64(n):return struct.pack(">Q",n)
def val(b):return struct.pack(">I",len(b))+b
def manifest(parts):
 raw=b"".join(v for _,v in parts)
 return json.dumps({"schema":1,"bytes":len(raw),"sha256":h(raw),"segments":[{"id":str(i),"bytes":len(v),"sha256":h(v)} for i,v in parts]},separators=(",",":")).encode()
def frame(op,doc,cap):return b"SDR1"+bytes([op])+u64(doc)+bytes.fromhex(cap)
def request(cap,doc,req,g,v,parts,m=None):
 return frame(6,doc,cap)+bytes.fromhex(req)+u64(g)+u64(v)+bytes([len(parts)])+b"".join(u64(i)+val(p) for i,p in parts)+val(manifest(parts) if m is None else m)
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
 if sys.argv[2]=="discard":sys.exit(0)
 h=exact(s,5);sys.stdout.buffer.write(h+exact(s,struct.unpack(">I",h[1:])[0]))
'''
with tempfile.TemporaryDirectory(prefix="sedra-v6-document.") as d:
 os.chmod(d,0o755)
 for name,mode,uid in (("db",0o700,owner),("ipc",0o711,owner)):
  path=pathlib.Path(d,name);path.mkdir();os.chown(path,uid,uid);path.chmod(mode)
 db=d+"/db/data";sock=d+"/ipc/broker.sock"
 def admin(*args,ok=True):
  p=subprocess.run([store,db,*map(str,args)],**identity(owner),capture_output=True,timeout=30)
  assert (p.returncode==0)==ok,(args[0],p.stderr[:120]);return p.stdout.decode().strip()
 def head():return tuple(map(int,admin("head").split("|")))
 def counts():
  with sqlite3.connect(db) as x:return tuple(x.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("objects","versions","roots","entries","doc_segments","doc_parts","doc_receipts"))
 def exchange(b,discard=False,path=sock):
  p=subprocess.run([sys.executable,"-I","-c",worker,path,"discard" if discard else "read"],input=b,**identity(guest),capture_output=True,timeout=40)
  assert p.returncode==0,p.stderr[:100]
  if discard:return
  assert len(p.stdout)>=5;code,n=struct.unpack(">BI",p.stdout[:5]);assert len(p.stdout)==5+n
  return code,p.stdout[5:]
 def received(r,g):
  assert r[0]==0 and len(r[1])==17 and r[1][0]==5,r[0]
  a,v=struct.unpack(">QQ",r[1][1:]);assert a==g and v>0
  return v
 def snap(doc,cap,root=None,path=sock):
  b=frame(5 if root is None else 8,doc,cap)+(u64(root) if root is not None else b"")
  code,raw=exchange(b,path=path);assert code==0 and raw[0]==4
  g,v=struct.unpack(">QQ",raw[1:17]);p=17
  def get():
   nonlocal p
   n=struct.unpack_from(">I",raw,p)[0];p+=4;b=raw[p:p+n];p+=n;return b
  m=get();n=raw[p];p+=1;parts=[]
  for _ in range(n):
   i=struct.unpack_from(">Q",raw,p)[0];p+=8;parts.append((i,get()))
  assert p==len(raw) and manifest(parts)==m
  return g,v,parts
 admin("init");admin("admin-doc-namespace",1);admin("admin-doc-namespace",2)
 cap=admin("admin-doc-issue",1,15);other=admin("admin-doc-issue",2,15)
 normal=admin("admin-issue",1,15);ro=admin("admin-issue",1,1);delegate=admin("cap-delegate",cap,7)
 initial=head();assert initial==(0,1)
 p=subprocess.Popen([store,db,"broker",sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 obs=None
 try:
  assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
  basecounts=counts();simple=[(2000,"документ".encode())]
  for wrong in (normal,ro,delegate,other):
   assert exchange(request(wrong,1,"22"*32,0,0,simple))==(3,b"")
  assert counts()==basecounts and head()==initial;ck("ordinary write/delegate or foreign scope cannot create segments")
  rr=subprocess.run([client,sock,"1"],input=(cap+"\n").encode(),**identity(guest),capture_output=True,timeout=60)
  assert rr.returncode==0,rr.stderr[:300];print(rr.stdout.decode().strip(),flush=True)
  g,r1=head();assert g==1;gg,v1,parts=snap(1,cap);assert gg==g and len(parts)==17
  raw=b"".join(b for _,b in parts);assert len(raw)==1048637 and h(raw)=="5ff91902321fed087870d8dc17216a4c2c14a77eaf9d904c7a65dd8989496909"
  receipt=exchange(frame(7,1,cap)+bytes.fromhex("11"*32));assert received(receipt,1)==v1;ck("real native runtime, codec and broker create 17 immutable segments plus manifest")
  assert snap(1,ro)[1]==v1 and snap(1,delegate)[1]==v1
  assert exchange(frame(8,1,ro)+u64(r1))==(3,b"")
  assert snap(1,delegate,r1)[1]==v1
  assert exchange(frame(5,2,cap))==(3,b"")
  assert exchange(frame(7,1,other)+bytes.fromhex("11"*32))==(3,b"")
  assert exchange(frame(7,1,cap)+bytes.fromhex("99"*32))==(3,b"")
  ck("snapshot/history rights and nondisclosing receipt status")
  # Try legacy ABI, textual guest path, trusted type-constrained write/copy/effect.
  sc=admin("admin-issue",1000,15);sc2=admin("admin-issue",1001,15)
  assert exchange(frame(1,1,cap))==(3,b"") and exchange(frame(1,1000,sc))==(3,b"")
  assert exchange(frame(2,1000,sc)+u64(r1))==(3,b"")
  legacy=b"SDR1\x03"+bytes.fromhex("33"*32)+u64(1)+b"\x01"+u64(1000)+bytes.fromhex(sc)+b"\x01"+val(b"changed")
  assert exchange(legacy)==(3,b"")
  admin("put",1,1000,"text","changed",ok=False)
  admin("flow-copy",1,1000,sc,1001,sc2,ok=False)
  admin("admin-effect-init");admin("effect-propose","ab"*32,1000,sc,ok=False)
  assert head()==(1,r1) and snap(1,cap)[2]==parts;ck("legacy read/write/copy/effect paths cannot bypass document types")
  before=counts()
  assert exchange(request(cap,1,"22"*32,0,v1,simple))==(4,b"")
  assert exchange(request(cap,1,"22"*32,1,0,simple))==(4,b"")
  assert exchange(request(cap,1,"22"*32,1,v1,simple,m=b"{}"))==(1,b"")
  assert exchange(request(cap,1,"22"*32,1,v1,[(2000,b"a"),(2000,b"b")]))==(1,b"")
  assert exchange(request(cap,1,"22"*32,1,v1,[(2000,b"\xff")]))==(1,b"")
  assert exchange(request(cap,1,"22"*32,1,v1,[(2000,b"x"*65537)]))==(1,b"")
  assert exchange(request(cap,1,"22"*32,1,v1,[(1000,b"reuse")]))==(3,b"")
  assert exchange(request(cap,1,"22"*32,1,v1,[(2,b"namespace collision")]))==(3,b"")
  assert exchange(request(cap,1,"11"*32,1,v1,simple))==(3,b"")
  assert counts()==before and head()==(1,r1);ck("stale CAS, malformed/corrupt manifest, duplicate/invalid/oversize parts, global identity collisions and request reuse")
  # Checkout before first publication; receipt and IDs survive; new branch from absent manifest.
  admin("checkout",1,1);assert head()==(2,1)
  assert exchange(frame(5,1,cap))==(3,b"")
  assert exchange(frame(7,1,cap)+bytes.fromhex("11"*32))==receipt
  assert exchange(request(cap,1,"22"*32,2,0,[(1000,b"reuse")]))==(3,b"")
  f=request(cap,1,"44"*32,2,0,simple);v2=received(exchange(f),3);g,r2=head();assert g==3 and v2!=v1
  assert snap(1,cap)[2]==simple and snap(1,cap,r1)[2]==parts
  assert exchange(f)==(0,b"\x05"+u64(3)+u64(v2)) and head()==(3,r2)
  ck("checkout retains live rights, original receipt and reserved IDs; sibling branch with distinct manifest version")
  # Maximum document and lost response; replay unchanged, prior roots preserved.
  maximum=[(3000+i,b"x"*65536) for i in range(31)]
  f=request(cap,1,"55"*32,3,v2,maximum);exchange(f,discard=True)
  v3=received(exchange(f),4);g,r3=head();assert g==4 and snap(1,cap)[2]==maximum and snap(1,cap,r2)[2]==simple
  assert received(exchange(frame(7,1,cap)+bytes.fromhex("55"*32)),4)==v3
  ck("32-object maximum 2031616 bytes, lost response and exact recovery")
  # Empty doc has zero segments, still manifest and receipt.
  empty=request(cap,1,"66"*32,4,v3,[]);v4=received(exchange(empty),5);g,r4=head();assert g==5 and snap(1,cap)[2]==[]
  ck("empty document publication and history")
  # Revoke root: delegated snapshot/receipt/replay denied even after checkout.
  admin("admin-revoke",cap);admin("checkout",5,r3);assert head()==(6,r3)
  for c in (cap,delegate):
   assert exchange(frame(5,1,c))==(3,b"") and exchange(frame(8,1,c)+u64(r1))==(3,b"")
  assert exchange(frame(7,1,cap)+bytes.fromhex("55"*32))==(3,b"") and exchange(f)==(3,b"")
  independent=admin("admin-doc-issue",1,7);assert snap(1,independent)[2]==maximum
  assert exchange(frame(7,1,independent)+bytes.fromhex("55"*32))==(3,b"")
  ck("root revocation cascades; checkout cannot resurrect rights; new grant cannot read original receipt")
  # Establish a confirmed receipt under the still-live independent grant before classification.
  live_frame=request(independent,1,"77"*32,6,v3,[(4000,b"new live revision")]);v5=received(exchange(live_frame),7)
  live_receipt=frame(7,1,independent)+bytes.fromhex("77"*32)
  assert received(exchange(live_receipt),7)==v5
  # Conservative doc-wide labels from any historical segment.
  admin("admin-classify",1000)
  assert exchange(live_receipt)==(3,b"") and exchange(live_frame)==(3,b"")
  assert exchange(frame(5,1,independent))==(3,b"") and exchange(frame(8,1,independent)+u64(r3))==(3,b"")
  assert exchange(request(independent,1,"88"*32,7,v5,[(4001,b"blocked")]))==(3,b"")
  with sqlite3.connect(db) as x:
   assert x.execute("SELECT count(*) FROM doc_segments d LEFT JOIN confidential c ON c.object_id=d.segment WHERE d.doc=1 AND c.object_id IS NULL").fetchone()==(0,)
   assert x.execute("SELECT count(*) FROM confidential WHERE object_id=1").fetchone()==(1,)
   assert x.execute("SELECT count(*) FROM doc_receipts").fetchone()==(5,)
  assert admin("integrity")=="ok";ck("classify historical segment quarantines all document versions and receipts; integrity")
  # Observer cannot invoke document profile.
  obs_sock=d+"/ipc/observer.sock";obs=subprocess.Popen([store,db,"broker-observe",obs_sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  assert select.select([obs.stdout],[],[],10)[0] and obs.stdout.readline().strip()==b"READY"
  assert exchange(frame(5,1,independent),path=obs_sock)==(1,b"");ck("observer profile rejects document ABI")
 finally:
  for child in (p,obs):
   if child is not None:
    if child.poll() is None:os.killpg(child.pid,signal.SIGKILL)
    child.communicate(timeout=10)
print("11 groups PASS",flush=True)
