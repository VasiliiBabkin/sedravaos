"""R5-002 local trusted operator UI; no public deployment or arbitrary code."""
import http.server, json, secrets, time, pathlib, http.client, threading, subprocess, socket, os, sys, pwd, grp, tempfile, shutil, ctypes, resource, select
APPS={"counter":{"increment","decrement","reset"},"stock":{"receive","ship"}}
HTML=pathlib.Path(__file__).with_name("desktop.html")
class Workspace:
 def __init__(self,invoke,act,admin,dirs):
  self.invoke,self.act,self.admin,self.dirs=invoke,act,admin,dirs
  self.serial=0;self.last={};self.blocked=set();self.revoked=set();self.roots=[]
  self.remember()
 def remember(self):
  g,r=map(int,self.admin("head").split("|"))
  if not self.roots or self.roots[-1]["generation"]!=g:self.roots.append({"generation":g,"root":r})
 def view(self,name):
  out=self.invoke(name,"show").splitlines()
  obj=out[0].split();assert obj[0]=="OBJECT" and obj[2]=="GENERATION"
  assert out[1].startswith("APP ")
  widgets=[]
  for line in out[2:]:
   kind,rest=line.split(" ",1)
   if kind=="TEXT":widgets.append({"kind":"text","text":rest})
   elif kind=="VALUE":
    key,val=rest.split("=",1);widgets.append({"kind":"value","key":key,"value":int(val)})
   elif kind=="BUTTON":
    action,label=rest.split(" | ",1);assert action in APPS[name];widgets.append({"kind":"button","action":action,"label":label})
   else:raise ValueError("unknown widget")
  return {"app":name,"name":out[1][4:],"object":int(obj[1]),"generation":int(obj[3]),"widgets":widgets}
 def dispatch(self,d):
  if not isinstance(d,dict) or set(d)-{"op","app","action","root"}:return 400,{"error":"invalid_request"}
  op=d.get("op");name=d.get("app")
  if not isinstance(op,str) or not isinstance(name,str) or name not in APPS:return 400,{"error":"invalid_request"}
  fields={"view":{"op","app"},"act":{"op","app","action"},"recover":{"op","app"},"history":{"op","app","root"},"revoke":{"op","app"},"rights":{"op","app"}}
  if op not in fields or set(d)!=fields[op]:return 400,{"error":"invalid_request"}
  if op=="act" and (not isinstance(d["action"],str) or d["action"] not in APPS[name]):return 400,{"error":"invalid_action"}
  if op=="history" and (type(d["root"]) is not int or d["root"] not in {x["root"] for x in self.roots}):return 400,{"error":"invalid_root"}
  if op=="rights":return 200,{"rights":[] if name in self.revoked else ["READ","WRITE","HISTORY"],"revoked":name in self.revoked,"pending":name in self.blocked,"roots":self.roots}
  if name in self.revoked:return 403,{"error":"revoked"}
  try:
   if op=="view":return 200,{**self.view(name),"roots":self.roots,"pending":name in self.blocked}
   if op=="revoke":
    self.admin("admin-revoke",self.caps[name]);self.revoked.add(name);return 200,{"revoked":True}
   if op=="history":
    out=self.invoke(name,"history",str(d["root"]));return 200,{"history":out}
   if op=="recover":
    if name not in self.last:return 409,{"error":"no_slot"}
    out=self.invoke(name,"recover","/slots/"+self.last[name]);self.blocked.discard(name);self.remember()
    return 200,{"receipt":out,"view":self.view(name),"roots":self.roots}
   if name in self.blocked:return 409,{"error":"pending_requires_recovery"}
   if self.serial>=64:return 429,{"error":"session_budget"}
   self.serial+=1;slot="visual-"+str(self.serial);self.last[name]=slot
   self.blocked.add(name)
   try:out=self.act(name,d["action"],slot)
   except Exception:
    # A trusted private slot with no frame means prepare did not publish a request.
    # Never overwrite a slot with a frame, including partial/corrupt frames.
    if not pathlib.Path(self.dirs[name][1],slot,"pending.bin").exists():self.blocked.discard(name)
    raise
   self.blocked.discard(name);self.remember()
   return 200,{"receipt":out,"view":self.view(name),"roots":self.roots}
  except (AssertionError,ValueError,OSError,RuntimeError,subprocess.SubprocessError):
   return 409,{"error":"not_confirmed","pending":name in self.blocked}
def front(fd,mode):
 # Executed in a fresh interpreter without the parent address space/capability map.
 assert os.getuid()==os.geteuid()!=0 and os.getgid()==os.getegid()!=0 and not os.getgroups()
 libc=ctypes.CDLL(None,use_errno=True)
 if libc.prctl(38,1,0,0,0)!=0:raise OSError("no_new_privs")
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
 resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
 channel=socket.socket(fileno=fd);channel.settimeout(40)
 def dispatch(d):
  raw=json.dumps(d,separators=(",",":")).encode()
  if not 1<=len(raw)<=1024:return 400,{"error":"invalid_request"}
  channel.sendall(raw)
  reply=channel.recv(65536)
  return json.loads(reply)
 status=dict(line.split(":",1) for line in pathlib.Path("/proc/self/status").read_text().splitlines() if ":" in line)
 assert int(status["CapEff"].strip(),16)==0 and status["NoNewPrivs"].strip()=="1"
 print("FRONT_UID="+str(os.geteuid())+" CAPEFF=0 NNP=1",flush=True)
 token=secrets.token_urlsafe(32);html=HTML.read_bytes();deadline=time.monotonic()+540
 class Handler(http.server.BaseHTTPRequestHandler):
  protocol_version="HTTP/1.0"
  def setup(self):
   super().setup();self.connection.settimeout(3)
  def log_message(self,*args):pass
  def send(self,status,body,typ="application/json"):
   if typ=="application/json":body=json.dumps(body,separators=(",",":")).encode()
   self.send_response(status);self.send_header("Content-Type",typ)
   self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store")
   self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer")
   self.send_header("X-Frame-Options","DENY")
   self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
   try:self.end_headers();self.wfile.write(body)
   except (BrokenPipeError,ConnectionResetError):pass
  def host_ok(self):
   return self.headers.get_all("Host")==[f"127.0.0.1:{server.server_port}"] and time.monotonic()<deadline
  def do_GET(self):
   if not self.host_ok():return self.send(403,{"error":"forbidden"})
   if self.path!="/":return self.send(404,{"error":"not_found"})
   self.send(200,html,"text/html; charset=utf-8")
  def do_POST(self):
   if not self.host_ok() or self.headers.get_all("Origin")!=[f"http://127.0.0.1:{server.server_port}"] or self.headers.get_all("X-Sedra-Session")!=[token]:return self.send(403,{"error":"forbidden"})
   if self.path!="/api":return self.send(404,{"error":"not_found"})
   if self.headers.get_all("Content-Type")!=["application/json"] or self.headers.get("Transfer-Encoding"):return self.send(400,{"error":"invalid_request"})
   lens=self.headers.get_all("Content-Length") or []
   if len(lens)!=1 or not lens[0].isascii() or not lens[0].isdigit() or len(lens[0])>4:return self.send(400,{"error":"invalid_length"})
   n=int(lens[0])
   if not 1<=n<=1024:return self.send(413,{"error":"too_large"})
   try:
    raw=self.rfile.read(n)
    if len(raw)!=n:return self.send(400,{"error":"invalid_length"})
    d=json.loads(raw)
   except (ValueError,UnicodeError):return self.send(400,{"error":"invalid_json"})
   status,out=dispatch(d);self.send(status,out)
 with http.server.HTTPServer(("127.0.0.1",0),Handler) as server:
  server.timeout=.5
  if mode=='test':
   # Verify parent-side packet and schema limits independently of the HTTP parser.
   channel.sendall(b"x"*1025);assert json.loads(channel.recv(65536))[0]==400
   channel.sendall(b'{"op":"shell","app":"counter"}');assert json.loads(channel.recv(65536))[0]==400
   print("PASS parent rejects oversized IPC and unlisted operation",flush=True)
   def checks():
    def req(data=None,headers=None,path="/api"):
     c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=30)
     h={"Content-Type":"application/json","Origin":f"http://127.0.0.1:{server.server_port}","X-Sedra-Session":token}
     if headers:h.update(headers)
     try:
      c.request("GET" if data is None else "POST",path,None if data is None else json.dumps(data),h)
      r=c.getresponse();raw=r.read();return r.status,(json.loads(raw) if r.getheader("Content-Type")=="application/json" else raw)
     finally:c.close()
    def call(op,app="counter",**kw):
     return req({"op":op,"app":app,**kw})
    assert req(path="/")[0]==200 and b"SedravaOS" in req(path="/")[1]
    assert req({"op":"view","app":"counter"},{"X-Sedra-Session":"wrong"})[0]==403
    assert req({"op":"view","app":"counter"},{"Origin":"https://other.invalid"})[0]==403
    assert req(path="/",headers={"Host":"other.invalid"})[0]==403
    assert req({"op":"view","app":"counter","extra":"x"})[0]==400
    assert req({"op":"act","app":"counter","action":"x"*1100})[0]==413
    print("PASS loopback host, origin, session token and request bounds",flush=True)
    status,v=call("view");assert status==200 and v["widgets"][1]["value"]==0 and v["widgets"][2]["action"]=="increment"
    assert call("view","stock")[1]["widgets"][1]["value"]==0
    print("PASS both declarative screens via real runtime HTTP bridge",flush=True)
    s,v=call("act",action="increment");assert s==200 and v["receipt"]=="COMMITTED|2|1" and v["view"]["widgets"][1]["value"]==1
    assert call("recover")[1]["receipt"]=="COMMITTED|2|1"
    assert call("history",root=2)[1]["history"]=="HISTORY root=2 count=0"
    print("PASS actual write, exact replay and historical read",flush=True)
    # The test client sends a real request and disconnects without reading the reply.
    payload=json.dumps({"op":"act","app":"counter","action":"increment"}).encode()
    with socket.create_connection(("127.0.0.1",server.server_port),timeout=5) as sock:
     sock.sendall((f"POST /api HTTP/1.0\r\nHost: 127.0.0.1:{server.server_port}\r\nOrigin: http://127.0.0.1:{server.server_port}\r\nX-Sedra-Session: {token}\r\nContent-Type: application/json\r\nContent-Length: {len(payload)}\r\n\r\n").encode()+payload)
    assert call("view")[1]["widgets"][1]["value"]==2
    assert call("recover")[1]["receipt"]=="COMMITTED|3|2"
    assert call("view")[1]["widgets"][1]["value"]==2
    print("PASS HTTP response discarded; recovery preserves one commit",flush=True)
    for i in range(5):assert call("act","stock",action="receive")[0]==200
    assert call("act","stock",action="receive")[0]==409 and call("view","stock")[1]["widgets"][1]["value"]==5
    assert call("act",action="ship")[0]==400
    print("PASS stock capacity and cross-catalog action denial",flush=True)
    assert call("revoke")[0]==200 and call("view")[0]==403 and call("recover")[0]==403
    assert call("rights")[1]["rights"]==[] and call("view","stock")[0]==200
    print("PASS revoke isolated from other app",flush=True)
   error=[]
   def run():
    try:checks()
    except BaseException as e:error.append(e)
    finally:server.shutdown()
   thread=threading.Thread(target=run);thread.start();server.serve_forever(poll_interval=.2);thread.join()
   if error:raise error[0]
   print("7 visual bridge groups PASS",flush=True)
  else:
   print(f"Local only: http://127.0.0.1:{server.server_port}/#session={token}",flush=True)
   while time.monotonic()<deadline:
    # Exit promptly when orchestrator closes its private socket, even when idle.
    if select.select([channel],[],[],0)[0] and channel.recv(1,socket.MSG_PEEK|socket.MSG_DONTWAIT)==b"":break
    server.handle_request()

def serve(invoke,act,admin,dirs,caps,test=False):
 # Root orchestrator only accepts bounded, allowlisted messages from its dedicated child.
 # No HTTP parsing or arbitrary command execution in this control path.
 w=Workspace(invoke,act,admin,dirs);w.caps=caps
 uid=61064
 for lookup in (pwd.getpwuid,grp.getgrgid):
  try:lookup(uid);raise AssertionError("frontend identity assigned")
  except KeyError:pass
 for p in pathlib.Path("/proc").iterdir():
  if p.name.isdigit():
   try:assert p.stat().st_uid!=uid
   except FileNotFoundError:pass
 with tempfile.TemporaryDirectory(prefix="sedra-front-",dir="/tmp") as tmp:
  os.chmod(tmp,0o755)
  for name in ("visual.py","desktop.html"):
   dst=pathlib.Path(tmp,name);shutil.copyfile(pathlib.Path(__file__).with_name(name),dst);dst.chmod(0o444)
  parent,child=socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
  with parent,child:
   p=subprocess.Popen([sys.executable,"-I","-B",tmp+"/visual.py","--front",str(child.fileno()),"test" if test else "serve"],user=uid,group=uid,extra_groups=[],umask=0o077,pass_fds=(child.fileno(),),stdin=subprocess.DEVNULL,env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"},cwd=tmp)
   child.close();parent.settimeout(1)
   deadline=time.monotonic()+550
   try:
    while time.monotonic()<deadline:
     try:raw,_,flags,_=parent.recvmsg(1024)
     except TimeoutError:
      if p.poll() is not None:break
      continue
     if not raw:break
     if flags&socket.MSG_TRUNC:out=(400,{"error":"too_large"})
     else:
      try:d=json.loads(raw)
      except (ValueError,UnicodeError,RecursionError):out=(400,{"error":"invalid_json"})
      else:out=w.dispatch(d)
     body=json.dumps(out,separators=(",",":")).encode()
     assert len(body)<65536
     try:parent.sendall(body)
     except (BrokenPipeError,ConnectionResetError):break
    assert p.wait(timeout=10)==0
   finally:
    if p.poll() is None:p.kill();p.wait(timeout=5)

if __name__=="__main__":
 assert len(sys.argv)==4 and sys.argv[1]=="--front" and sys.argv[3] in ("test","serve")
 front(int(sys.argv[2]),sys.argv[3])
