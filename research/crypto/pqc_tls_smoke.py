"""Loopback-only TLS group compatibility, not production network integration."""
import os,pathlib,socket,subprocess,sys,tempfile,time
prefix=pathlib.Path(sys.argv[1]).resolve()
o=str(prefix/"bin/openssl")
env=dict(os.environ,LD_LIBRARY_PATH=str(prefix/"lib"),OPENSSL_MODULES=str(prefix/"lib/ossl-modules"))
def run(args,**kw):
 return subprocess.run([o,*args],env=env,capture_output=True,timeout=20,**kw)
with tempfile.TemporaryDirectory(prefix="sedra-pqc-tls.") as d:
 d=pathlib.Path(d)
 # Classical certificate deliberately isolates the hybrid key agreement check.
 cert=run(["req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:prime256v1","-noenc","-days","1","-subj","/CN=localhost","-addext","subjectAltName=DNS:localhost","-keyout",str(d/"key"),"-out",str(d/"cert")])
 assert cert.returncode==0,cert.stderr.decode()
 with socket.socket() as s:
  s.bind(("127.0.0.1",0));port=s.getsockname()[1]
 addr=f"127.0.0.1:{port}"
 with (d/"server.log").open("wb") as log:
  p=subprocess.Popen([o,"s_server","-accept",addr,"-tls1_3","-groups","X25519MLKEM768","-cert",str(d/"cert"),"-key",str(d/"key"),"-quiet","-www"],env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log)
  try:
   for _ in range(50):
    assert p.poll() is None,"server failed"
    try:
     with socket.create_connection(("127.0.0.1",port),timeout=.2):pass
     break
    except OSError:time.sleep(.1)
   else:raise RuntimeError("loopback server not ready")
   args=["s_client","-connect",addr,"-servername","localhost","-verify_hostname","localhost","-verify_return_error","-CAfile",str(d/"cert"),"-tls1_3","-brief"]
   a=run(args+["-groups","X25519MLKEM768"],input=b"GET / HTTP/1.0\r\n\r\n")
   evidence=(a.stdout+a.stderr).decode(errors="replace")
   assert a.returncode==0,evidence
   assert "TLSv1.3" in evidence and "X25519MLKEM768" in evidence and "Verification: OK" in evidence,evidence
   for line in evidence.splitlines():
    if any(w in line for w in ("Protocol version","Ciphersuite","Verification","Negotiated TLS1.3 group","Server Temp Key")):print(line)
   b=run(args+["-groups","X25519"],input=b"")
   assert b.returncode!=0,(b.stdout+b.stderr).decode(errors="replace")
   assert b"handshake failure" in b.stderr.lower(),b.stderr.decode(errors="replace")
   print("PASS strict hybrid TLS 1.3; classical-only group rejected")
  finally:
   p.terminate()
   try:p.wait(timeout=5)
   except subprocess.TimeoutExpired:p.kill();p.wait()
