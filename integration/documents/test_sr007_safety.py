#!/usr/bin/env python3
"""SR-007 pool safety/availability fixtures, synthetic UID-separated database."""
import concurrent.futures as cf, hashlib,json,os,pathlib,pwd,grp,select,socket,sqlite3,subprocess,sys,tempfile,threading,time
from bench_sr007 import OWNER,GUEST,identity,frame,request,exchange,u64,val
def guest(sock,cap,mode):
 cap=bytes.fromhex(cap)
 if mode=="stall":
  with socket.socket(socket.AF_UNIX) as s:
   s.settimeout(8);s.connect(sock);s.sendall(b"\x00")
   print("READY",flush=True)
   t=time.monotonic();assert s.recv(1)==b"";print(time.monotonic()-t,flush=True)
 elif mode=="read":
  code,raw,t=exchange(sock,frame(5,1,cap));assert code==0
  print(t/1e6,flush=True)
 elif mode=="write":
  data=json.load(sys.stdin);b=request(1,cap,bytes.fromhex(data["req"]),data["g"],data["v"],data["id"],b"new")
  code,raw,t=exchange(sock,b);print(json.dumps([code,raw.hex(),t]),flush=True)
def main(binary):
 with tempfile.TemporaryDirectory(prefix="sr007-safety.") as d:
  os.chmod(d,0o755)
  for name,mode in (("db",0o700),("ipc",0o711)):
   p=pathlib.Path(d,name);p.mkdir();os.chown(p,OWNER,OWNER);p.chmod(mode)
  db=d+"/db/data";sock=d+"/ipc/sock"
  def admin(*args):return subprocess.check_output([binary,db,*map(str,args)],**identity(OWNER),timeout=30).strip()
  def spawn(mode,cap):
   return subprocess.Popen([sys.executable,__file__,"guest",sock,mode],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**identity(GUEST),env={"PATH":"/usr/bin:/bin","PYTHONDONTWRITEBYTECODE":"1"})
  admin("init");admin("admin-doc-namespace",1)
  cap=admin("admin-doc-issue",1,15).decode()
  p=subprocess.Popen([binary,db,"broker",sock,str(GUEST)],**identity(OWNER),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
  children=[]
  try:
   assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline()==b"READY\n"
   def write(c,g,v,id):
    x=spawn("write",c);data={"g":g,"v":v,"id":id,"req":hashlib.sha256(u64(id)).hexdigest()}
    o,e=x.communicate((c+"\n"+json.dumps(data)).encode(),timeout=20);assert x.returncode==0,e
    return json.loads(o)
   code,raw,_=write(cap,0,0,1000);assert code==0
   v=int.from_bytes(bytes.fromhex(raw)[9:17],"big")
   stall=spawn("stall",cap);children.append(stall);stall.stdin.write((cap+"\n").encode());stall.stdin.flush()
   assert select.select([stall.stdout],[],[],5)[0] and stall.stdout.readline()==b"READY\n"
   # Ensure the partial frame has reached the listener.
   time.sleep(.10)
   read=spawn("read",cap);children.append(read)
   o,e=read.communicate((cap+"\n").encode(),timeout=10);assert read.returncode==0,e
   delay=float(o);o,e=stall.communicate(timeout=10);assert stall.returncode==0,e
   stall_s=float(o);assert 0.5<stall_s<4.0
   print(json.dumps({"stall_read_ms":delay,"stall_close_s":stall_s}),flush=True)
   # Revoke racing with publication from a new root grant. Audit order is authoritative.
   # Each iteration starts from exact current generation and manifest version.
   for i in range(24):
    c=admin("admin-doc-issue",1,15).decode()
    g=int(admin("head").split(b"|")[0])
    barrier=threading.Barrier(2)
    def w():barrier.wait();return write(c,g,v,2000+i)
    def revoke():barrier.wait();admin("admin-revoke",c)
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
     a=ex.submit(w);b=ex.submit(revoke);code,raw,_=a.result();b.result()
    assert code in (0,3)
    with sqlite3.connect(db) as con:
     # grant is most recent cap; compare events on that ID.
     events=[x[0] for x in con.execute("SELECT action FROM authority_events WHERE cap_id=(SELECT max(id) FROM caps) ORDER BY seq")]
     if code==0:
      assert events==["write","revoke"],events
      v=int.from_bytes(bytes.fromhex(raw)[9:17],"big")
     else:assert events==["revoke"],events
    # After revoke, old grant cannot publish again.
    code2,_,_=write(c,g,v,4000+i);assert code2==3
   assert admin("integrity")==b"ok"
   print("PASS 24 revocation/publication races; no successful write after revoke",flush=True)
  finally:
   for c in children:
    if c.poll() is None:c.kill();c.wait(timeout=5)
   p.kill();p.wait(timeout=10)
if __name__=="__main__":
 if sys.argv[1]=="guest":guest(sys.argv[2],sys.stdin.readline().strip(),sys.argv[3]);sys.exit()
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
  print(pathlib.Path(binary).name,flush=True);main(binary)
