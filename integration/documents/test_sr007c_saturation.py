#!/usr/bin/env python3
"""Bounded ingress saturation, recovery and wrong-peer isolation on synthetic DB."""
import hashlib,json,os,pathlib,pwd,grp,select,socket,sqlite3,subprocess,sys,tempfile,time
from bench_sr007 import OWNER,GUEST,identity,frame,request,exchange,u64
def worker(sock):
 x=json.load(sys.stdin);cap=bytes.fromhex(x["cap"])
 def read():return exchange(sock,frame(5,1,cap))
 if x["mode"]=="seed":
  code,raw,_=exchange(sock,request(1,cap,hashlib.sha256(b"seed").digest(),0,0,1000,b"seed"))
  assert code==0 and raw[:9]==b"\x05"+u64(1);return
 if x["mode"]=="read":
  code,raw,_=read();assert code==0 and raw[:9]==b"\x04"+u64(1);return
 if x["mode"]=="wrong":
  try:
   with socket.socket(socket.AF_UNIX) as s:
    s.settimeout(4);s.connect(sock);s.sendall(b"\x00")
    assert s.recv(1)==b""
  except (ConnectionResetError,BrokenPipeError):pass
  return
 # Four active partial headers, then eight waiting; queue must close excess.
 sockets=[]
 try:
  for i in range(12):
   s=socket.socket(socket.AF_UNIX);s.settimeout(5);s.connect(sock);s.sendall(b"\x00");sockets.append(s)
   if i==3:time.sleep(.12)
  time.sleep(.15)
  t=time.monotonic();rejected=0
  for i in range(8):
   try:
    with socket.socket(socket.AF_UNIX) as s:
     s.settimeout(.18);s.connect(sock);s.sendall(b"\x00");assert s.recv(1)==b"";rejected+=1
   except (ConnectionResetError,BrokenPipeError):rejected+=1
  assert rejected==8
  assert time.monotonic()-t<1.6
  # The accepted partial requests must expire without any DB operation.
  start=time.monotonic()
  for s in sockets:
   try:assert s.recv(1)==b""
   except ConnectionResetError:pass
  elapsed=time.monotonic()-start
  assert elapsed<4.0
  for s in sockets:s.close()
  sockets=[]
  code,raw,ns=read();assert code==0 and raw[:9]==b"\x04"+u64(1)
  print(json.dumps({"active_and_queued":12,"overflow_closed":rejected,"remaining_drain_s":elapsed,"recovery_read_ms":ns/1e6}),flush=True)
 finally:
  for s in sockets:s.close()
def main(binary):
 with tempfile.TemporaryDirectory(prefix="sr007c-saturation.") as d:
  os.chmod(d,0o755)
  for name,mode in (("db",0o700),("ipc",0o711)):
   p=pathlib.Path(d,name);p.mkdir();os.chown(p,OWNER,OWNER);p.chmod(mode)
  db=d+"/db/data";sock=d+"/ipc/sock"
  def admin(*args):return subprocess.check_output([binary,db,*map(str,args)],**identity(OWNER),timeout=15).strip()
  admin("init");admin("admin-doc-namespace",1);cap=admin("admin-doc-issue",1,15).decode()
  p=subprocess.Popen([binary,db,"broker",sock,str(GUEST)],**identity(OWNER),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
  try:
   assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline()==b"READY\n"
   def run(mode,uid=GUEST):
    return subprocess.check_output([sys.executable,__file__,"worker",sock],input=json.dumps({"mode":mode,"cap":cap}).encode(),**identity(uid),timeout=25,env={"PATH":"/usr/bin:/bin","PYTHONDONTWRITEBYTECODE":"1"})
   run("seed")
   for i in range(3):print(run("saturate").decode().strip(),flush=True)
   for i in range(16):run("wrong",OWNER)
   run("read")
   with sqlite3.connect(db) as c:
    assert c.execute("SELECT generation FROM state").fetchone()==(1,)
    assert c.execute("SELECT count(*) FROM doc_receipts").fetchone()==(1,)
    assert c.execute("SELECT count(*) FROM doc_segments").fetchone()==(1,)
    assert not c.execute("PRAGMA foreign_key_check").fetchall()
   assert admin("integrity")==b"ok"
   print("PASS 3 saturation rounds, 24 overflow closures, 16 wrong UID connections, no unintended changes",flush=True)
  finally:p.kill();p.wait(timeout=10)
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
 main(sys.argv[1])
