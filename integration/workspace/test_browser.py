"""Trusted root test driver, launches browser as existing development user.
No public bind, token not printed. All input data are synthetic."""
import os,sys,pathlib,subprocess,signal,pwd,select,time,shutil,stat
assert os.geteuid()==0
store,workspace,base,out,user=sys.argv[1:]
base=pathlib.Path(base).resolve();out=pathlib.Path(out).resolve()
rec=pwd.getpwnam(user);assert rec.pw_uid!=0 and base.stat().st_uid==rec.pw_uid
assert not out.exists()
out.mkdir(mode=0o700);os.chown(out,rec.pw_uid,rec.pw_gid)
# Browser script is trusted and copied outside the root-private source checkout.
script=out.parent/"browser_check.py";assert not script.exists()
shutil.copyfile(pathlib.Path(__file__).with_name("browser_check.py"),script);script.chmod(0o444)
p=subprocess.Popen([sys.executable,"-u",str(pathlib.Path(__file__).with_name("test_workspace.py")),store,workspace,"--visual"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
try:
 url=None
 for _ in range(5):
  assert select.select([p.stdout],[],[],20)[0],"workspace did not start"
  line=p.stdout.readline().decode().strip()
  if line.startswith("Local only: "):url=line[len("Local only: "):];break
  if line.startswith("FRONT_UID="):print(line,flush=True)
 assert url and url.startswith("http://127.0.0.1:")
 env={"PATH":"/usr/bin:/bin","HOME":str(out),"LANG":"C.UTF-8","PLAYWRIGHT_BROWSERS_PATH":str(base/"browsers"),"LD_LIBRARY_PATH":str(base/"libs/usr/lib/x86_64-linux-gnu")}
 q=subprocess.run([str(base/"venv/bin/python"),"-I",str(script),str(out)],input=(url+"\n").encode(),capture_output=True,user=rec.pw_uid,group=rec.pw_gid,extra_groups=[],umask=0o077,env=env,timeout=120)
 print(q.stdout.decode().replace(url,"[private URL]"),end="",flush=True)
 if q.returncode!=0:
  print(q.stderr.decode().replace(url,"[private URL]").replace(url.split("#session=")[1],"[redacted]"),flush=True)
  raise AssertionError("browser test failed")
 for n in ("counter.png","stock.png","mobile.png"):
  f=out/n;st=f.lstat();assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 1000<st.st_size<2_000_000 and f.read_bytes()[:8]==b"\x89PNG\r\n\x1a\n"
finally:
 if p.poll() is None:p.terminate()
 try:stdout,stderr=p.communicate(timeout=30)
 except subprocess.TimeoutExpired:
  p.kill();p.wait(timeout=5);p.stdout.close();p.stderr.close();raise
 script.unlink()
 assert p.returncode==0,("workspace shutdown failed",p.returncode)
 print("WORKSPACE_CLOSED",flush=True)
