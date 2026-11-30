"""R5-004 native two-object transaction integration; synthetic data only."""
import os,sys,pathlib,tempfile,pwd,grp,subprocess,select,signal,hashlib,sqlite3,socket,struct
store,client=map(lambda x:str(pathlib.Path(x).resolve()),sys.argv[1:])
assert os.geteuid()==0
owner,guest=61071,61072
for u in (owner,guest):
 for lookup in (pwd.getpwuid,grp.getgrgid):
  try:lookup(u);raise AssertionError("identity assigned")
  except KeyError:pass
 for p in pathlib.Path("/proc").iterdir():
  if p.name.isdigit():
   try:assert p.stat().st_uid!=u
   except FileNotFoundError:pass
def identity(u):return dict(user=u,group=u,extra_groups=[],umask=0o077)
def ck(s):print("PASS",s,flush=True)
with tempfile.TemporaryDirectory() as d:
 os.chmod(d,0o755)
 for name,mode,uid in (("db",0o700,owner),("ipc",0o711,owner),("slots",0o700,guest)):
  p=d+"/"+name;os.mkdir(p);os.chown(p,uid,uid);os.chmod(p,mode)
 db=d+"/db/data";sock=d+"/ipc/broker.sock"
 def admin(*args,ok=True):
  p=subprocess.run([store,db,*map(str,args)],**identity(owner),capture_output=True,timeout=15)
  assert p.returncode==(0 if ok else 1),(args[0],p.stderr[:150]);return p.stdout.decode().strip()
 def state(g,a,b):
  gg,root=map(int,admin("head").split("|"));assert gg==g
  assert [int(bytes.fromhex(admin("read",root,i).split("|")[1]).decode()) for i in (3,4)]==[a,b]
  print(f"STATE generation={g} left={a} right={b} total={a+b}",flush=True)
  return root
 def slot(n):
  p=d+"/slots/"+n;os.mkdir(p,0o700);os.chown(p,guest,guest);return p
 admin("init");admin("put",0,3,"int","10",4,"int","20")
 caps=[admin("admin-issue",i,7) for i in (3,4)]
 def inp(c,req=None):
  return ("\n".join(c+([hashlib.sha256(req.encode()).hexdigest()] if req is not None else []))+"\n").encode()
 def invoke(*args,c=None,req=None,err=None,path=sock):
  p=subprocess.run([client,path,*args],input=inp(caps if c is None else c,req),**identity(guest),capture_output=True,timeout=25)
  if err:assert p.returncode==1 and p.stderr.decode().strip()==err,(args[0],p.returncode,p.stderr)
  else:assert p.returncode==0,(args[0],p.stderr)
  return p.stdout.decode().strip()
 p=subprocess.Popen([store,db,"broker",sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
  root=state(1,10,20)
  out=invoke("show");print(out,flush=True);assert "VALUE left=10" in out and "VALUE right=20" in out;ck("real declaration and two bound objects")
  s=slot("first");assert invoke("act",s,"move",req="first")=="COMMITTED|2";state(2,5,25)
  assert invoke("recover",s)=="COMMITTED|2";state(2,5,25);ck("two-object atomic transaction and exact replay")
  out=invoke("history",str(root));assert "VALUE left=10" in out and "VALUE right=20" in out;ck("historical pair")
  s=slot("second");assert invoke("act",s,"move",req="second")=="COMMITTED|3";state(3,0,30)
  s=slot("invalid");invoke("act",s,"move",req="invalid",err="Rejected");assert not os.path.exists(s+"/pending.bin");state(3,0,30);ck("invariant violation publishes neither object")
  ro=[caps[0],admin("admin-issue",4,1)];s=slot("readonly");invoke("act",s,"return_goods",req="readonly",c=ro,err="NotConfirmed");state(3,0,30);ck("missing write permission on second object rolls back entire transaction")
  s=slot("pending");assert invoke("test-prepare",s,"return_goods",req="pending")=="DURABLE_PENDING";state(3,0,30)
  admin("admin-revoke",caps[1]);invoke("recover",s,err="NotConfirmed");state(3,0,30);ck("revocation after durable prepare prevents both writes")
  caps[1]=admin("admin-issue",4,7);invoke("recover",s,err="Journal");state(3,0,30);ck("journal bound to original capabilities")
  s=slot("stale");invoke("test-prepare",s,"return_goods",req="stale");admin("put",3,3,"int","5",4,"int","25");invoke("recover",s,err="NotConfirmed");state(4,5,25);ck("stale frame cannot overwrite newer state")
  # Interpose a guest proxy on exactly two real reads. After first read,
  # parent changes both objects via trusted transaction, then allows second read.
  proxy_path=d+"/slots/proxy.sock"
  proxy_code=r'''
import socket,struct,sys
def exact(s,n):
 b=b""
 while len(b)<n:
  c=s.recv(n-len(b))
  if not c:raise EOFError()
  b+=c
 return b
with socket.socket(socket.AF_UNIX) as server:
 server.bind(sys.argv[1]);server.listen(1);print("READY",flush=True)
 for i in range(2):
  with server.accept()[0] as a,socket.socket(socket.AF_UNIX) as b:
   b.connect(sys.argv[2]);h=exact(a,4);b.sendall(h+exact(a,struct.unpack(">I",h)[0]))
   h=exact(b,5);a.sendall(h+exact(b,struct.unpack(">I",h[1:])[0]))
   if i==0:
    print("FIRST",flush=True)
    assert sys.stdin.readline()=="continue\n"
'''
  q=subprocess.Popen([sys.executable,"-u","-c",proxy_code,proxy_path,sock],**identity(guest),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  c=None
  try:
   assert select.select([q.stdout],[],[],10)[0] and q.stdout.readline().strip()==b"READY"
   c=subprocess.Popen([client,proxy_path,"show"],**identity(guest),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   c.stdin.write(inp(caps));c.stdin.close();c.stdin=None
   assert select.select([q.stdout],[],[],10)[0] and q.stdout.readline().strip()==b"FIRST"
   admin("put",4,3,"int","10",4,"int","20");q.stdin.write(b"continue\n");q.stdin.flush()
   out,err=c.communicate(timeout=15);assert c.returncode==1 and err.strip()==b"NotConfirmed" and not out,(out,err)
   assert q.wait(timeout=10)==0;state(5,10,20);ck("real interleaved reads reject mixed generations")
  finally:
   for child in (c,q):
    if child is not None and child.poll() is None:child.kill();child.wait(timeout=5)
  s=slot("new");assert invoke("act",s,"move",req="new")=="COMMITTED|6";state(6,5,25)
  with sqlite3.connect(db) as x:assert x.execute("SELECT count(*) FROM receipts").fetchone()==(3,)
  assert admin("integrity")=="ok";ck("fresh action after conflict, receipt count and integrity")
 finally:
  if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
  p.communicate(timeout=10)
print("10 groups PASS")
