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
# Actual independent writer processes, same namespace and base generation.
with tempfile.TemporaryDirectory(prefix="sedra-doc-race.") as d:
 db=str(pathlib.Path(d)/"race.db")
 cap=subprocess.check_output([exe,"fault-init",db],timeout=20).strip()
 children=[]
 try:
  for mode in ("a","b"):
   p=subprocess.Popen([exe,"race-"+mode,db],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   children.append(p)
  for p in children:p.stdin.write(cap+b"\n");p.stdin.flush()
  outcomes=[]
  for p in children:
   out,err=p.communicate(timeout=60);assert p.returncode==0,err[:300];outcomes.append(out.strip())
  assert sorted(outcomes)==[b"COMMITTED",b"CONFLICT"],outcomes
 finally:
  for p in children:
   if p.poll() is None:p.kill();p.wait(timeout=10)
 r=subprocess.run([exe,"race-check",db],input=cap+b"\n",capture_output=True,timeout=60)
 assert r.returncode==0,r.stderr[:300];print(r.stdout.decode().strip(),flush=True)
print("LDOC_FAULT_AND_RACE_PASS",flush=True)
