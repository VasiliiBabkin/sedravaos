import os,sys,pathlib,tempfile,subprocess,select,signal,hashlib,concurrent.futures,sqlite3
exe=str(pathlib.Path(sys.argv[1]).resolve())
def ident(n):return hashlib.sha256(str(n).encode()).hexdigest()
def ck(n):print("PASS",n,flush=True)
with tempfile.TemporaryDirectory() as d:
 db=d+"/data";sink=pathlib.Path(db+".effect-sink");sink.touch(mode=0o600)
 def call(*a,ok=True,body=None):
    p=subprocess.run([exe,db,*map(str,a)],input=body,capture_output=True,timeout=15)
    assert p.returncode==(0 if ok else 1),(a[0],p.returncode,p.stderr[:200]);return p.stdout.decode().strip()
 def propose(n,c,object=1,ok=True):
    b=("effect-propose\n"+"".join(str(x).encode().hex()+"\n" for x in (ident(n),object,c))).encode()
    return call("request",body=b,ok=ok)
 def approve(n,ok=True):return call("admin-effect-approve",ident(n),ok=ok)
 def dispatch(n,ok=True):return call("admin-effect-dispatch",ident(n),ok=ok)
 def status(n):return call("admin-effect-status",ident(n))
 def lines():return sink.read_text().splitlines()
 def crash(n,mode,marker):
    p=subprocess.Popen([exe,db,mode,ident(n)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:
        assert select.select([p.stdout],[],[],8)[0] and p.stdout.readline().strip()==marker.encode()
        os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=8)
    finally:
        if p.poll() is None:os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=8)
 call("init");call("put",0,1,"text","a",2,"text","b");cap=call("admin-issue",1,9)
 propose(1,cap,ok=False);call("admin-effect-init");call("admin-effect-init")
 assert propose(1,cap)=="PROPOSED";approve(1,ok=False);dispatch(1,ok=False);assert lines()==[];ck("default deny and explicit initialization")
 call("admin-effect-policy",1);assert propose(1,cap)=="PROPOSED";propose(1,cap,2,ok=False);approve(1);assert status(1)=="APPROVED";assert dispatch(1)=="CONFIRMED";dispatch(1,ok=False);assert lines()==[ident(1)];ck("explicit approval and no duplicate dispatch")
 propose(2,cap);approve(2);call("admin-effect-policy",0);call("admin-effect-policy",1);dispatch(2,ok=False);assert status(2)=="APPROVED" and lines()==[ident(1)];ck("policy epoch invalidates stale approval")
 child=call("cap-delegate",cap,1);propose(3,child);approve(3);call("admin-revoke",cap);dispatch(3,ok=False);propose(3,child,ok=False);ck("ancestor revocation before claim")
 live=call("admin-issue",1,1);propose(4,live);approve(4);crash(4,"test-effect-before","CLAIMED");assert status(4)=="IN_FLIGHT_OR_UNKNOWN" and lines()==[ident(1)];dispatch(4,ok=False);ck("crash after durable claim before effect")
 propose(5,live);approve(5);crash(5,"test-effect-after","ACTED");assert status(5)=="IN_FLIGHT_OR_UNKNOWN" and lines()==[ident(1),ident(5)];dispatch(5,ok=False);ck("crash after external action before confirmation")
 call("checkout",1,1);assert status(5)=="IN_FLIGHT_OR_UNKNOWN";dispatch(5,ok=False);assert lines()==[ident(1),ident(5)];ck("historical checkout cannot replay effect")
 propose(6,live);approve(6)
 def race(_):
    p=subprocess.run([exe,db,"admin-effect-dispatch",ident(6)],capture_output=True,timeout=15);assert p.returncode in (0,1);return p.returncode
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:assert list(pool.map(race,range(16))).count(0)==1
 assert lines().count(ident(6))==1 and status(6)=="CONFIRMED";ck("16 concurrent dispatches claim once")
 propose(7,live);approve(7);sink.rename(sink.with_suffix(".saved"));dispatch(7,ok=False);assert status(7)=="IN_FLIGHT_OR_UNKNOWN";sink.with_suffix(".saved").rename(sink);dispatch(7,ok=False);ck("missing sink fails conservatively")
 propose(8,live);approve(8);p=subprocess.run([exe,db,"request"],input=b"admin-effect-dispatch\n",capture_output=True);assert p.returncode==1 and status(8)=="APPROVED";ck("administrative effects denied through guest pipe")
 with sqlite3.connect(db) as c:
    assert c.execute("SELECT count(*) FROM effects").fetchone()==(8,)
    assert not any(live in str(row) for row in c.execute("SELECT * FROM effects"))
 assert call("integrity")=="ok";ck("ledger integrity and no raw bearer")
print("11 groups PASS")
