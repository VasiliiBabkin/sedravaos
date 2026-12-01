#!/usr/bin/env python3
"""Deterministic actual broker read/auth races on isolated WAL database."""
import hashlib,json,os,pathlib,pwd,grp,select,sqlite3,subprocess,sys,tempfile
from bench_sr007 import OWNER,GUEST,identity,frame,request,exchange,u64
def worker(sock):
 x=json.load(sys.stdin);cap=bytes.fromhex(x["cap"])
 if x["op"]==6:
  b=request(1,cap,hashlib.sha256(u64(x["id"])).digest(),x["g"],x["v"],x["id"],x["text"].encode())
 else:b=frame(x["op"],1,cap)+(u64(x["root"]) if x["op"]==8 else b"")
 code,raw,_=exchange(sock,b);print(json.dumps([code,raw.hex()]),flush=True)
def main(binary):
 with tempfile.TemporaryDirectory(prefix="sr007b.") as d:
  os.chmod(d,0o755)
  for name,mode in (("db",0o700),("ipc",0o711)):
   p=pathlib.Path(d,name);p.mkdir();os.chown(p,OWNER,OWNER);p.chmod(mode)
  db=d+"/db/data";sock=d+"/ipc/sock"
  def admin(*args):return subprocess.check_output([binary,db,*map(str,args)],**identity(OWNER),timeout=15).strip()
  admin("init")
  out=subprocess.check_output([sys.executable,"-I","-c","import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print(c.execute('PRAGMA journal_mode=WAL').fetchone()[0]); c.close()",db],**identity(OWNER),timeout=15)
  assert out.strip()==b"wal"
  admin("admin-doc-namespace",1);cap=admin("admin-doc-issue",1,15).decode()
  p=subprocess.Popen([binary,db,"broker",sock,str(GUEST)],**identity(OWNER),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env={**os.environ,"SEDRA_TEST_READ_PAUSE":"authorized"})
  children=[]
  try:
   assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline()==b"READY\n"
   def spawn(op,c=cap,**kw):
    q=subprocess.Popen([sys.executable,__file__,"worker",sock],**identity(GUEST),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={"PATH":"/usr/bin:/bin","PYTHONDONTWRITEBYTECODE":"1"})
    children.append(q);q.stdin.write(json.dumps({"op":op,"cap":c,**kw}).encode());q.stdin.close();q.stdin=None
    return q
   def finish(q):
    o,e=q.communicate(timeout=15);assert q.returncode==0,e
    code,raw=json.loads(o);return code,bytes.fromhex(raw)
   def pause(q):
    assert select.select([p.stdout],[],[],8)[0] and p.stdout.readline()==b"READ_AUTHORIZED\n"
    assert q.poll() is None
   def release(q):
    p.stdin.write(b"continue\n");p.stdin.flush();return finish(q)
   def publish(g,v,id,text):
    code,raw=finish(spawn(6,g=g,v=v,id=id,text=text))
    assert code==0 and raw[:9]==b"\x05"+u64(g+1)
    return int.from_bytes(raw[9:17],"big")
   def snap(raw,g,v,id,text):
    assert raw[:17]==b"\x04"+u64(g)+u64(v)
    n=int.from_bytes(raw[17:21],"big");m=json.loads(raw[21:21+n]);data=text.encode()
    assert m=={"schema":1,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"segments":[{"id":str(id),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}]}
    assert raw[21+n:]==b"\x01"+u64(id)+len(data).to_bytes(4,"big")+data
   v1=publish(0,0,1000,"первая редакция")
   root1=int(admin("head").split(b"|")[1])
   q=spawn(5);pause(q)
   v2=publish(1,v1,1001,"вторая редакция") # commits while reader is paused
   code,raw=release(q);assert code==0;snap(raw,1,v1,1000,"первая редакция")
   q=spawn(5);pause(q);code,raw=release(q);assert code==0;snap(raw,2,v2,1001,"вторая редакция")
   print("PASS WAL: concurrent publication, old coherent snapshot, new coherent snapshot",flush=True)
   # A revoke committed during the paused read must suppress the buffered result.
   readcap=admin("admin-issue",1,5).decode()
   q=spawn(8,c=readcap,root=root1);pause(q);admin("admin-revoke",readcap)
   assert release(q)==(3,b"")
   assert finish(spawn(5,c=readcap))==(3,b"")
   assert finish(spawn(8,c=readcap,root=root1))==(3,b"")
   print("PASS WAL: revoke during historical read, fresh reads denied",flush=True)
   # Classification of a historical segment protects all revisions.
   q=spawn(5);pause(q);admin("admin-classify",1000);assert release(q)==(3,b"")
   assert finish(spawn(5))==(3,b"")
   assert finish(spawn(8,root=root1))==(3,b"")
   print("PASS WAL: classification during read suppresses all revisions",flush=True)
   assert admin("integrity")==b"ok"
   with sqlite3.connect(db) as c:
    assert c.execute("SELECT generation FROM state").fetchone()==(2,)
    assert c.execute("SELECT count(*) FROM doc_receipts").fetchone()==(2,)
    assert not c.execute("PRAGMA foreign_key_check").fetchall()
   print("3 groups PASS",flush=True)
  finally:
   for q in children:
    if q.poll() is None:q.kill();q.wait(timeout=5)
   p.kill();p.wait(timeout=10)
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
