#!/usr/bin/env python3
"""LDOC-OS-001 transport preflight on unchanged v5, NOT DocumentStore acceptance.
Root only for synthetic distinct UIDs. No production data. Pre-existing writable
objects intentionally prove missing create-only/immutable semantics.
"""
import hashlib,json,os,pathlib,pwd,grp,select,signal,socket,sqlite3,struct,subprocess,sys,tempfile
store,document=map(lambda x:str(pathlib.Path(x).resolve()),sys.argv[1:])
assert os.geteuid()==0
owner,guest=61075,61076
for u in (owner,guest):
 for lookup in (pwd.getpwuid,grp.getgrgid):
  try:lookup(u);raise AssertionError("identity assigned")
  except KeyError:pass
 for p in pathlib.Path("/proc").iterdir():
  if p.name.isdigit():
   try:assert p.stat().st_uid!=u
   except FileNotFoundError:pass
def identity(u):return dict(user=u,group=u,extra_groups=[],umask=0o077)
def h(raw):return hashlib.sha256(raw).hexdigest()
raw=pathlib.Path(document).read_bytes()
assert len(raw)==1048637 and h(raw)=="5ff91902321fed087870d8dc17216a4c2c14a77eaf9d904c7a65dd8989496909"
def segments(raw):
 raw.decode("utf8");a=[];start=0
 while start<len(raw):
  end=min(start+65536,len(raw))
  while end<len(raw) and raw[end]&0xc0==0x80:end-=1
  a.append(raw[start:end]);start=end
 return a
def manifest(raw,ids,parts):
 return json.dumps({"schema":1,"bytes":len(raw),"sha256":h(raw),"segments":[{"id":str(i),"bytes":len(p),"sha256":h(p)} for i,p in zip(ids,parts)]},separators=(",",":")).encode()
def exact(s,n):
 out=bytearray()
 while len(out)<n:
  b=s.recv(n-len(out))
  if not b:raise EOFError()
  out.extend(b)
 return bytes(out)
with tempfile.TemporaryDirectory(prefix="sedra-ldoc-transport.") as d:
 os.chmod(d,0o755)
 for name,mode in (("db",0o700),("ipc",0o711)):
  p=pathlib.Path(d,name);p.mkdir();os.chown(p,owner,owner);p.chmod(mode)
 db=d+"/db/data";sock=d+"/ipc/broker.sock"
 def admin(*args,ok=True):
  p=subprocess.run([store,db,*map(str,args)],**identity(owner),capture_output=True,timeout=20)
  assert (p.returncode==0)==ok,(args[0],p.stderr[:120]);return p.stdout.decode().strip()
 def head():return tuple(map(int,admin("head").split("|")))
 admin("init")
 admin("admin-issue",99,7,ok=False)
 print("PASS fresh object capability cannot be issued by v5",flush=True)
 # Preprovision 32 empty text objects, solely for ABI transport experiment.
 admin("put",0,*[x for i in range(1,33) for x in (i,"text","")])
 caps={i:bytes.fromhex(admin("admin-issue",i,7)) for i in range(1,33)}
 ro=bytes.fromhex(admin("admin-issue",2,1))
 p=subprocess.Popen([store,db,"broker",sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 # Client in separate guest process; root never impersonates a guest by editing DB.
 worker=r'''
import os,sys,socket,struct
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
 hdr=exact(s,5);sys.stdout.buffer.write(hdr+exact(s,struct.unpack(">I",hdr[1:])[0]))
'''
 def exchange(frame,discard=False):
  p=subprocess.run([sys.executable,"-I","-c",worker,sock,"discard" if discard else "read"],input=frame,**identity(guest),capture_output=True,timeout=40)
  assert p.returncode==0,p.stderr[:100]
  if discard:return
  assert len(p.stdout)>=5;status,n=struct.unpack(">BI",p.stdout[:5]);assert len(p.stdout)==5+n
  return status,p.stdout[5:]
 def frame(req,g,items):
  return b"SDR1\x03"+hashlib.sha256(req.encode()).digest()+struct.pack(">QB",g,len(items))+b"".join(struct.pack(">Q",i)+cap+struct.pack(">BI",1,len(v))+v for i,cap,v in items)
 def read(i,root=None,cap=None):
  b=b"SDR1"+bytes([2 if root is not None else 1])+struct.pack(">Q",i)+(caps[i] if cap is None else cap)
  if root is not None:b+=struct.pack(">Q",root)
  code,payload=exchange(b);assert code==0 and payload[0]==1 and payload[9]==1
  g=struct.unpack(">Q",payload[1:9])[0];n=struct.unpack(">I",payload[10:14])[0]
  assert n==len(payload)-14
  return g,payload[14:]
 def check_doc(root,expected):
  g,m=read(1,root);m=json.loads(m);parts=[]
  for seg in m["segments"]:
   gg,b=read(int(seg["id"]),root);assert gg==g and len(b)==seg["bytes"] and h(b)==seg["sha256"]
   b.decode("utf8");parts.append(b)
  result=b"".join(parts);assert result==expected and len(result)==m["bytes"] and h(result)==m["sha256"]
 def batch(req,g,raw,override=None):
  ps=segments(raw);ids=list(range(2,2+len(ps)));assert len(ids)<=31
  items=[(i,caps[i] if override!=i else ro,b) for i,b in zip(ids,ps)]+[(1,caps[1],manifest(raw,ids,ps))]
  return frame(req,g,items)
 try:
  assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
  old=head()
  f=batch("mixed",old[0],raw)
  assert exchange(f)==(0,b"\x02"+struct.pack(">Q",old[0]+1))
  g,r=head();assert g==2;check_doc(r,raw)
  print(f"PASS native-produced {len(raw)} bytes, {len(segments(raw))} segments, actual SDR1 batch and historical read, SHA256 {h(raw)}",flush=True)
  assert exchange(f)==(0,b"\x02"+struct.pack(">Q",2)) and head()==(g,r)
  print("PASS exact frame replay, generation unchanged",flush=True)
  deny=batch("denied",g,raw+b"!",override=2);assert exchange(deny)==(3,b"") and head()==(g,r)
  assert exchange(batch("stale",1,raw+b"!"))==(3,b"") and head()==(g,r)
  print("PASS missing segment write and stale generation reject whole batch",flush=True)
  too=frame("too",g,[(2,caps[2],b"a"*65537)]);assert exchange(too)==(1,b"")
  dup=frame("dup",g,[(2,caps[2],b"a"),(2,caps[2],b"b")]);assert exchange(dup)==(1,b"")
  inv=frame("invalid",g,[(2,caps[2],b"\xff")]);assert exchange(inv)==(1,b"")
  many=frame("33",g,[(i,caps.get(i,b"\0"*32),b"a") for i in range(1,34)]);assert exchange(many)==(1,b"")
  assert head()==(g,r);print("PASS 65537 bytes, 33 objects, duplicate IDs and invalid UTF8 rejected",flush=True)
  maximum=b"a"*(31*65536)
  ff=batch("max",g,maximum);exchange(ff,discard=True)
  # Broker is sequential; replay same frame cannot duplicate. The first send
  # may have committed; check state via trusted operator after recovery.
  assert exchange(ff)==(0,b"\x02"+struct.pack(">Q",3))
  gg,rr=head();assert gg==3;check_doc(rr,maximum);check_doc(r,raw)
  print(f"PASS 32-object / 64 KiB boundary, {len(maximum)} bytes, lost response + exact replay, prior version preserved",flush=True)
  # A separate write to a segment is permitted by v5; manifest remains old.
  assert exchange(frame("mutability",gg,[(2,caps[2],b"tamper")]))==(0,b"\x02"+struct.pack(">Q",4))
  assert read(2)[1]==b"tamper";check_doc(rr,maximum)
  print("EXPECTED GAP: current v5 permits modifying a segment; document immutability not enforced",flush=True)
  assert admin("integrity")=="ok"
  with sqlite3.connect(db) as c:assert c.execute("SELECT count(*) FROM receipts").fetchone()==(3,)
  print("LDOC_TRANSPORT_PREFLIGHT_PASS (5 positive groups, 1 expected gap; NOT DocumentStore)",flush=True)
 finally:
  if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
  p.communicate(timeout=10)
