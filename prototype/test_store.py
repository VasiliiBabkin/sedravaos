import os, sys, tempfile, subprocess, signal, select, pathlib, sqlite3
exe = str(pathlib.Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as d:
    db = d + "/objects.db"
    def run(*args, ok=True):
        p = subprocess.run([exe,db,*map(str,args)],capture_output=True,text=True,timeout=15)
        assert (p.returncode==0)==ok,(args,p.returncode,p.stderr)
        return p.stdout.strip()
    def head(): return tuple(map(int,run("head").split("|")))
    def read(root,id): return run("read",root,id)
    def check(name): print("PASS",name,flush=True)
    run("init"); assert head()==(0,1); check("initial state")
    run("put",0,1,"text","hello",2,"int","42"); g,r=head(); assert g==1 and read(r,1)=="text|68656C6C6F" and read(r,2)=="int|3432"; check("atomic create two typed objects")
    run("put",g,1,"text","O'Reilly;\n SELECT 1; --"); g2,r2=head(); assert g2==2 and r2!=r and read(r,1)=="text|68656C6C6F"; assert read(r2,1)=="text|"+("O'Reilly;\n SELECT 1; --".encode().hex().upper());check("immutable old version and literal payload")
    run("put",g2,1,"text","should roll back",2,"text","wrong type",ok=False); assert head()==(g2,r2) and read(r2,1).startswith("text|");check("whole transaction rollback on type error")
    run("put",g,1,"text","stale",ok=False); assert head()==(g2,r2);check("stale generation rejected")
    run("checkout",g2,r); g3,r3=head(); assert (g3,r3)==(3,r);run("put",g,1,"text","ABA",ok=False);check("checkout advances generation and rejects ABA")
    p1=subprocess.Popen([exe,db,"put",str(g3),"1","text","writer1"],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    p2=subprocess.Popen([exe,db,"put",str(g3),"1","text","writer2"],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    p1.communicate(timeout=15);p2.communicate(timeout=15);assert sorted([p1.returncode,p2.returncode])==[0,1];g4,r4=head();assert g4==4;check("two concurrent writers exactly one commit")
    p=subprocess.Popen([exe,db,"test-pause-put",str(g4),"1","text","uncommitted","2","int","99"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
    try:
        ready,_,_=select.select([p.stdout],[],[],10);assert ready and p.stdout.readline().strip()=="STAGED","failpoint not reached"
        os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=10)
    finally:
        if p.poll() is None: os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=10)
    assert head()==(g4,r4) and read(r4,2)=="int|3432";check("SIGKILL during staged two-object transaction")
    run("init");assert head()==(g4,r4);assert run("integrity")=="ok";check("reopen and database integrity")
    run("read",9999,1,ok=False);run("checkout",g4,9999,ok=False);run("put",g4,1,"int","1",ok=False);assert head()==(g4,r4);check("invalid historical root and type rejected")
    with sqlite3.connect(db) as c: assert c.execute("SELECT count(*) FROM versions").fetchone()[0]==4
    check("failed writes left no versions")
print("11 tests PASS")
