"""R5-005 native typed note fixture, synthetic data, separate non-root UIDs."""
import os,sys,pathlib,tempfile,pwd,grp,subprocess,select,signal,hashlib,sqlite3,struct
store,client=map(lambda x:str(pathlib.Path(x).resolve()),sys.argv[1:])
assert os.geteuid()==0
owner,guest=61073,61074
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
  path=d+"/"+name;os.mkdir(path);os.chown(path,uid,uid);os.chmod(path,mode)
 db=d+"/db/data";sock=d+"/ipc/broker.sock"
 def admin(*args):
  p=subprocess.run([store,db,*map(str,args)],**identity(owner),capture_output=True,timeout=15)
  assert p.returncode==0,(args[0],p.stderr[:150]);return p.stdout.decode().strip()
 def state(g,title,body,rev):
  gg,r=map(int,admin("head").split("|"));assert gg==g
  vals=[]
  for i in (5,6,7):
   kind,raw=admin("read",r,i).split("|");s=bytes.fromhex(raw).decode();vals.append(int(s) if kind=="int" else s)
  assert vals==[title,body,rev],(g,vals)
  print(f"STATE generation={g} title_length={len(title)} body_length={len(body)} revision={rev}",flush=True)
  return r
 def slot(n):
  p=d+"/slots/"+n;os.mkdir(p,0o700);os.chown(p,guest,guest);return p
 admin("init");admin("put",0,5,"text","Untitled",6,"text","",7,"int","0")
 caps=[admin("admin-issue",i,7) for i in (5,6,7)]
 def payload(v):
  b=v.encode() if isinstance(v,str) else v
  return struct.pack(">I",len(b))+b
 def invoke(*args,c=None,req=None,fields=None,err=None):
  data=("\n".join(caps if c is None else c)+"\n").encode()
  if req is not None:data+=hashlib.sha256(req.encode()).hexdigest().encode()+b"\n"
  if fields is not None:data+=b"".join(map(payload,fields))
  p=subprocess.run([client,sock,*map(str,args)],input=data,**identity(guest),capture_output=True,timeout=25)
  if err:assert p.returncode==1 and p.stderr.decode().strip()==err,(args[0],p.returncode,p.stderr)
  else:assert p.returncode==0,(args[0],p.stderr)
  return p.stdout.decode().strip()
 def shown(out,k,v):assert f"TEXT_VALUE {k} {v.encode().hex()}" in out
 p=subprocess.Popen([store,db,"broker",sock,str(guest)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
  root=state(1,"Untitled","",0)
  out=invoke("show");assert "OBJECT title 5 text" in out and "OBJECT body 6 text" in out and "OBJECT revision 7 int" in out and "INPUT title " in out and "INT revision 0" in out;ck("typed object index and declared input widgets")
  title="Моя заметка";body="Первая строка\nВторая строка: 'quotes' 😀\nBUTTON fake | test"
  s=slot("first");assert invoke("save",s,1,req="first",fields=[title,body])=="COMMITTED|2"
  state(2,title,body,1);out=invoke("show");shown(out,"title",title);shown(out,"body",body);assert "BUTTON fake" not in out
  assert invoke("recover",s)=="COMMITTED|2";state(2,title,body,1);ck("Unicode multiline three-object save and exact receipt replay")
  out=invoke("history",root);shown(out,"title","Untitled");assert "INT revision 0" in out;ck("historical typed read")
  for n,fields in [("empty",["",body]),("oversize",[title,"я"*1025]),("utf8",[title,b"\xff"])]:
   s=slot(n);invoke("save",s,2,req=n,fields=fields,err="Rejected");assert not os.path.exists(s+"/pending.bin")
  state(2,title,body,1);ck("empty title, oversize and invalid UTF8 denied before journal")
  s=slot("stale");invoke("save",s,1,req="stale",fields=["Stale","draft"],err="NotConfirmed");assert not os.path.exists(s+"/pending.bin");state(2,title,body,1);ck("old editor generation cannot overwrite newer document")
  ro=caps.copy();ro[1]=admin("admin-issue",6,1)
  s=slot("readonly");invoke("save",s,2,c=ro,req="readonly",fields=["Other","new"],err="NotConfirmed");state(2,title,body,1);ck("missing body write right aborts title, body and revision")
  s=slot("boundary");big="😀"*1024;assert invoke("save",s,2,req="boundary",fields=[title,big])=="COMMITTED|3";state(3,title,big,2);ck("1024 Unicode scalar boundary accepted")
  s=slot("pending");assert invoke("test-prepare",s,3,req="pending",fields=["Next","text"])=="DURABLE_PENDING"
  admin("admin-revoke",caps[1]);invoke("recover",s,err="NotConfirmed");state(3,title,big,2);ck("revoked body right blocks exact prepared frame")
  caps[1]=admin("admin-issue",6,7);invoke("recover",s,err="Journal");state(3,title,big,2);ck("replacement capability cannot reinterpret old journal")
  s=slot("clear");assert invoke("save",s,3,req="clear",fields=[title,""])=="COMMITTED|4";state(4,title,"",3)
  with sqlite3.connect(db) as x:assert x.execute("SELECT count(*) FROM receipts").fetchone()==(3,)
  assert admin("integrity")=="ok";ck("empty body and receipt integrity")
 finally:
  if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
  p.communicate(timeout=10)
print("10 groups PASS")
