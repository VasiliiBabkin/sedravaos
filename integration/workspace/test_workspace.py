"""R5-001: actual native Sedrava workspace inside two disposable Linux sandboxes.

Trusted root test orchestrator only, fixed binaries and synthetic objects.
No public service, permanent accounts, or arbitrary guest code.
"""
import os,sys,pathlib,tempfile,pwd,grp,subprocess,select,signal,shutil,re,uuid,hashlib,time
store,client=map(lambda p:str(pathlib.Path(p).resolve()),sys.argv[1:3])
interactive=sys.argv[3:]==["--interactive"]
visual=sys.argv[3:] in (["--visual"],["--visual-test"])
assert len(sys.argv)==3 or interactive or visual
assert os.geteuid()==0
owner=61061
guests={"counter":None,"stock":None}
for u in [owner]:
 for lookup in (pwd.getpwuid,grp.getgrgid):
  try:lookup(u);raise AssertionError("identity assigned")
  except KeyError:pass
 for p in os.listdir("/proc"):
  if p.isdigit():
   try:assert os.stat("/proc/"+p).st_uid!=u
   except FileNotFoundError:pass
def identity(u):return dict(user=u,group=u,extra_groups=[],umask=0o077)
def ck(s):print("PASS",s,flush=True)
def stop(p):
 if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
 p.communicate(timeout=10)
with tempfile.TemporaryDirectory(dir="/tmp") as d:
 os.chmod(d,0o755)
 root=d+"/root";os.mkdir(root);os.chmod(root,0o755)
 # Copy only the trusted, precompiled executable and resolved dynamic libraries.
 for name in ("ipc","slots","dev","proc","sys","tmp","var","run","home","etc"):
  os.mkdir(root+"/"+name);os.chmod(root+"/"+name,0o755)
 shutil.copyfile(client,root+"/workspace");os.chmod(root+"/workspace",0o755)
 deps=subprocess.check_output(["ldd",client],text=True)
 assert "not found" not in deps
 for path in re.findall(r"(?:=>\s+|^\s*)(/[^\s]+)\s+\(",deps,re.M):
  dst=pathlib.Path(root+path);dst.parent.mkdir(parents=True,exist_ok=True)
  for parent in dst.parents:
   if parent==pathlib.Path(root):break
   parent.chmod(0o755)
  shutil.copyfile(path,dst);dst.chmod(0o755)
 dbdir=d+"/db";os.mkdir(dbdir);os.chown(dbdir,owner,owner);os.chmod(dbdir,0o700)
 db=dbdir+"/data"
 def admin(*args):
  p=subprocess.run([store,db,*map(str,args)],**identity(owner),capture_output=True,timeout=15)
  assert p.returncode==0,(args[0],p.stderr[:150]);return p.stdout.decode().strip()
 admin("init");admin("put",0,1,"int","0",2,"int","0")
 caps={name:admin("admin-issue",i,7) for i,name in enumerate(guests,1)}
 read_only=admin("admin-issue",2,1)
 brokers=[];dirs={};units=[];anchors={};users={}
 def value(i):
  g,r=map(int,admin("head").split("|"));v=admin("read",r,i)
  return g,int(bytes.fromhex(v.split("|")[1]).decode())
 def start(name):
  # Reserve one systemd dynamic identity for the lifetime of this lab session.
  user="slab"+uuid.uuid4().hex[:12];anchor="sedra-lab-"+uuid.uuid4().hex[:12]
  try:pwd.getpwnam(user);raise AssertionError("identity collision")
  except KeyError:pass
  anchors[name]=anchor;users[name]=user
  p=subprocess.run(["systemd-run","--quiet","--collect","--unit="+anchor,"-p","DynamicUser=yes","-p","User="+user,"-p","PrivateNetwork=yes","-p","NoNewPrivileges=yes","-p","CapabilityBoundingSet=","-p","ProtectSystem=strict","-p","ProtectHome=yes","-p","PrivateDevices=yes","-p","RuntimeMaxSec=900s","/usr/bin/sleep","890"],capture_output=True,timeout=10)
  assert p.returncode==0,p.stderr[:300]
  for _ in range(40):
   try:
    rec=pwd.getpwnam(user);group=grp.getgrnam(user);break
   except KeyError:time.sleep(.1)
  else:raise AssertionError("dynamic identity not ready")
  u=rec.pw_uid;assert u>=61184 and u<=65519 and rec.pw_gid==u and group.gr_gid==u and u not in guests.values()
  guests[name]=u
  ipc=d+"/"+name+"-ipc";slots=d+"/"+name+"-slots"
  for p,mode,uid in ((ipc,0o711,owner),(slots,0o700,u)):
   os.mkdir(p);os.chown(p,uid,uid);os.chmod(p,mode)
  dirs[name]=(ipc,slots)
  p=subprocess.Popen([store,db,"broker",ipc+"/broker.sock",str(u)],**identity(owner),stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  brokers.append(p)
  assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"READY"
 def invoke(name,*args,cap=None,err=None,app=None,slot=None,request=None):
  u=guests[name];assert subprocess.run(["systemctl","is-active","--quiet",anchors[name]],timeout=5).returncode==0 and pwd.getpwnam(users[name]).pw_uid==u
  ipc,slots=dirs[name];unit="sedra-lab-"+uuid.uuid4().hex[:12];units.append(unit)
  if slot is not None:
   target=slots+"/"+slot
   if not os.path.exists(target):os.mkdir(target,0o700);os.chown(target,u,u)
  props=["DynamicUser=yes","User="+users[name],"RootDirectory="+root,"BindReadOnlyPaths="+ipc+":/ipc","BindPaths="+slots+":/slots","ReadWritePaths=/slots","PrivateNetwork=yes","RestrictAddressFamilies=AF_UNIX","NoNewPrivileges=yes","CapabilityBoundingSet=","PrivateDevices=yes","ProtectSystem=strict","ProtectHome=yes","RestrictNamespaces=yes","SystemCallFilter=~@mount @raw-io @reboot @swap @debug","MemoryMax=256M","TasksMax=8","CPUQuota=50%","RuntimeMaxSec=15s","LimitNOFILE=32","LimitAS=256M","UMask=0077","KillMode=control-group"]
  cmd=["systemd-run","--quiet","--wait","--collect","--pipe","--unit="+unit,*[x for p in props for x in ("-p",p)],"/workspace"]
  if args==("catalog",):cmd+=["catalog"];data=b""
  else:
   cmd+=["/ipc/broker.sock",app or name,*args]
   data=((caps[name] if cap is None else cap)+"\n").encode()
   if request is not None:data+=(hashlib.sha256(request.encode()).hexdigest()+"\n").encode()
  try:p=subprocess.run(cmd,input=data,capture_output=True,timeout=25)
  finally:subprocess.run(["systemctl","stop",unit],capture_output=True,timeout=10)
  if err:assert p.returncode!=0 and err in p.stderr.decode(),(args,p.returncode,p.stderr[:500])
  else:assert p.returncode==0,(args,p.returncode,p.stderr[:500])
  return p.stdout.decode().strip()
 def act(name,action,slot):
  return invoke(name,"act","/slots/"+slot,action,slot=slot,request=name+"-"+slot)
 def console():
  print("SedravaOS Research Workspace | disposable synthetic session")
  print("catalog | open counter/stock | show | act ACTION | history ROOT | recover | rights | revoke | quit")
  name="counter";last={};revoked=set();serial=0
  while True:
   print(name+"> ",end="",flush=True)
   line=sys.stdin.readline(1024)
   if not line:break
   parts=line.strip().split()
   if not parts:continue
   try:
    if parts==["quit"]:break
    if parts==["catalog"]:print(invoke(name,"catalog"));continue
    if len(parts)==2 and parts[0]=="open" and parts[1] in guests:
     name=parts[1];print(invoke(name,"show"));continue
    if parts==["show"]:print(invoke(name,"show"));continue
    if parts==["rights"]:print("rights: REVOKED" if name in revoked else "rights: READ, WRITE, HISTORY");continue
    if parts==["revoke"] and name not in revoked:
     admin("admin-revoke",caps[name]);revoked.add(name);print("REVOKED");continue
    if len(parts)==2 and parts[0]=="history" and parts[1].isascii() and parts[1].isdigit() and len(parts[1])<=19:
     print(invoke(name,"history",parts[1]));continue
    if len(parts)==2 and parts[0]=="act" and parts[1] in ({"increment","decrement","reset"} if name=="counter" else {"receive","ship"}):
     if serial>=64:print("session action budget exhausted");continue
     serial+=1;slot="manual-"+str(serial);last[name]=slot
     print(act(name,parts[1],slot));continue
    if parts==["recover"] and name in last:
     print(invoke(name,"recover","/slots/"+last[name]));continue
    print("Unknown or unavailable command")
   except AssertionError:
    print("Action refused or outcome not confirmed; no automatic recomputation. Use recover for the last slot.")
  print("SESSION CLOSED")
 try:
  for n in guests:start(n)
  if visual:
   import visual as ui
   def expired(_sig,_frame):raise TimeoutError("visual session lifetime exceeded")
   def close_session(_sig,_frame):raise SystemExit(0)
   previous=signal.signal(signal.SIGALRM,expired);previous_term=signal.signal(signal.SIGTERM,close_session);signal.alarm(600)
   try:ui.serve(invoke,act,admin,dirs,caps,test=sys.argv[3:]==["--visual-test"])
   finally:signal.alarm(0);signal.signal(signal.SIGALRM,previous);signal.signal(signal.SIGTERM,previous_term)
   sys.exit(0)
  if interactive:
   # End before either anchor can expire and its UID can be recycled.
   def expired(_sig,_frame):raise TimeoutError("session lifetime exceeded")
   previous=signal.signal(signal.SIGALRM,expired);signal.alarm(600)
   try:console()
   except TimeoutError:print("SESSION EXPIRED")
   finally:signal.alarm(0);signal.signal(signal.SIGALRM,previous)
   sys.exit(0)
  assert invoke("counter","catalog")=="counter | Counter\nstock | Stock";ck("actual native catalog")
  a=invoke("counter","show");b=invoke("stock","show");print(a,flush=True);print(b,flush=True)
  assert "VALUE count=0" in a and "BUTTON decrement | Subtract" in a
  assert "VALUE stock=0" in b and "BUTTON receive | Receive" in b;ck("screens and buttons rendered from actual Sedrava declarations")
  assert act("counter","increment","c1")=="COMMITTED|2|1";assert value(1)==(2,1) and value(2)==(2,0)
  assert invoke("counter","recover","/slots/c1")=="COMMITTED|2|1";assert value(1)==(2,1);ck("isolated counter action and durable replay")
  for i in range(5):assert act("stock","receive","s"+str(i))==f"COMMITTED|{3+i}|{i+1}"
  assert value(2)==(7,5);print(invoke("stock","show"),flush=True)
  invoke("stock","act","/slots/overflow","receive",slot="overflow",request="overflow",err="Rejected");assert value(2)==(7,5);ck("stock rules enforce capacity")
  assert invoke("stock","history","2")=="HISTORY root=2 stock=0";assert invoke("counter","history","2")=="HISTORY root=2 count=0";ck("authorized historical object read")
  invoke("stock","history","2",cap=read_only,err="NotConfirmed")
  invoke("stock","act","/slots/read-only","ship",slot="read-only",request="ro",cap=read_only,err="NotConfirmed");assert value(2)==(7,5);ck("read-only capability denies history and write")
  invoke("counter","show",app="stock",err="NotConfirmed")
  invoke("stock","show",app="counter",err="NotConfirmed");ck("object-scope isolation between applications")
  invoke("counter","recover","/slots/c1",app="stock",err="Journal");ck("pending frame cannot be replayed as another app")
  admin("checkout",7,2);assert value(1)==(8,0) and value(2)==(8,0)
  assert invoke("counter","recover","/slots/c1")=="COMMITTED|2|1";assert value(1)==(8,0);ck("checkout restores data without reapplying old receipt")
  admin("admin-revoke",caps["counter"])
  invoke("counter","show",err="NotConfirmed");invoke("counter","recover","/slots/c1",err="NotConfirmed")
  assert act("stock","receive","after-revoke")=="COMMITTED|9|1";ck("revocation survives checkout and leaves other app operational")
  invoke("stock","act","/slots/bad-action","not-a-button",slot="bad-action",request="bad",err="Rejected")
  assert admin("integrity")=="ok";ck("unknown action refused; integrity")
 finally:
  for p in brokers:stop(p)
  for u in units:subprocess.run(["systemctl","stop",u],capture_output=True,timeout=10)
  for u in anchors.values():subprocess.run(["systemctl","stop",u],capture_output=True,timeout=10)
print("11 groups PASS")
