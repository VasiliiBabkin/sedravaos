#!/usr/bin/env python3
"""Kill isolated candidate at exact barriers; not a power-loss test."""
import pathlib,select,subprocess,sys,tempfile
exe=str(pathlib.Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory(prefix="sedra-doc-crash.") as d:
 for mode in ("before","after"):
  db=str(pathlib.Path(d)/(mode+".db"))
  cap=subprocess.check_output([exe,"fault-init",db],timeout=20).strip()
  assert len(cap)==64
  p=subprocess.Popen([exe,"fault-"+mode,db],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
  try:
   p.stdin.write(cap+b"\n");p.stdin.flush()
   assert select.select([p.stdout],[],[],60)[0],"missing barrier"
   assert p.stdout.readline().strip()==(mode.upper()+"_COMMIT").encode()
   assert p.poll() is None
   p.kill();assert p.wait(timeout=10)==-9
  finally:
   if p.poll() is None:p.kill();p.wait(timeout=10)
   p.stdin.close();p.stdout.close();p.stderr.close()
  r=subprocess.run([exe,"fault-check-"+mode,db],input=cap+b"\n",capture_output=True,timeout=60)
  assert r.returncode==0,r.stderr[:300]
  print(r.stdout.decode().strip(),flush=True)
print("LDOC_FAULT_PASS",flush=True)
