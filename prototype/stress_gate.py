import hashlib, os,sys,subprocess,sqlite3,tempfile,pathlib,random,time,signal,select,statistics,json
from concurrent.futures import ThreadPoolExecutor
EXE=os.fsencode(str(pathlib.Path(sys.argv[1]).resolve()))
R=random.Random(20261129)
stats={}; failures=[]; times=[]
def invoke(db,*args):
    cmd=[EXE,os.fsencode(db)]+[a if isinstance(a,bytes) else str(a).encode() for a in args]
    t=time.monotonic()
    p=subprocess.run(cmd,capture_output=True,timeout=12)
    times.append((time.monotonic()-t)*1000)
    return p
def call(db,*args,ok=True):
    p=invoke(db,*args)
    assert (p.returncode==0)==ok,(args[0],p.returncode,p.stderr[:160])
    assert p.returncode in (0,1),(args[0],p.returncode)
    return p.stdout.decode().strip()
def head(db): return tuple(map(int,call(db,"head").split("|")))
def val(db,root,id): return call(db,"read",root,id).split("|",1)[1]
def enc(s): return s.encode().hex().upper()
def integrity(db):
    assert call(db,"integrity")=="ok"
    with sqlite3.connect(db) as c:
        assert c.execute("PRAGMA foreign_key_check").fetchall()==[]
def fresh(d,name):
    db=str(pathlib.Path(d)/name);call(db,"init");call(db,"put",0,1,"text","0",2,"text","0");return db
def phase(name,fn,d):
    start=time.monotonic()
    try:
        stats[name]={"status":"PASS",**fn(d)}
        if stats[name].get("finding"):stats[name]["status"]="FAIL";failures.append(name)
    except Exception as e:
        stats[name]={"status":"FAIL","error":repr(e)[:500]};failures.append(name)
    stats[name]["seconds"]=round(time.monotonic()-start,3)
    print(name,json.dumps(stats[name]),flush=True)
def differential(d):
    db=fresh(d,"diff.db");g,root=head(db)
    snapshots={1:{},root:{1:"0",2:"0"}}
    caps={}
    def issue(obj,m):
        t=call(db,"admin-issue",obj,m);caps[t]=[obj,m,None,False];return t
    def live(t):
        obj,m,p,rev=caps[t]
        return not rev and (p is None or live(p))
    for obj in (1,2):
        issue(obj,15);issue(obj,1)
    accepted=denied=0;counts={}
    for step in range(400):
        op=R.choice(["issue","delegate","revoke","read","history","write","checkout","mixed"])
        counts[op]=counts.get(op,0)+1
        t=R.choice(list(caps));obj,m,parent,rev=caps[t];active=live(t)
        if op=="issue":issue(R.choice([1,2]),R.randint(1,15));accepted+=1
        elif op=="delegate":
            rights=R.randint(1,15);ok=active and bool(m&8) and (rights&m)==rights
            out=call(db,"cap-delegate",t,rights,ok=ok)
            if ok:caps[out]=[obj,rights,t,False]
            accepted+=ok;denied+=not ok
        elif op=="revoke":
            ok=not rev;call(db,"admin-revoke",t,ok=ok)
            if ok:caps[t][3]=True
            accepted+=ok;denied+=not ok
        elif op in ("read","history"):
            target=R.choice([1,2]);rr=root if op=="read" else R.choice(list(snapshots))
            required=1 if op=="read" else 5
            ok=active and obj==target and (m&required)==required and target in snapshots[rr]
            out=call(db,"cap-read" if op=="read" else "cap-history",t,target,*(() if op=="read" else (rr,)),ok=ok)
            if ok:assert out=="text|"+enc(snapshots[rr][target])
            accepted+=ok;denied+=not ok
        elif op=="checkout":
            rr=R.choice(list(snapshots));call(db,"checkout",g,rr);g+=1;root=rr;accepted+=1
        else:
            target=R.choice([1,2]);v="s"+str(step)+"'☃\n";expected=g if R.random()<0.8 else max(0,g-1)
            ok=active and obj==target and bool(m&2) and expected==g and target in snapshots[root]
            if op=="mixed":
                # second distinct object always carries the wrong object's capability
                call(db,"cap-put",expected,target,"text",v,t,3-target,"text","x",t,ok=False);denied+=1
            else:
                call(db,"cap-put",expected,target,"text",v,t,ok=ok)
                if ok:
                    old=snapshots[root].copy();old[target]=v;g+=1;actual_g,root=head(db);assert actual_g==g and root not in snapshots;snapshots[root]=old
                accepted+=ok;denied+=not ok
        assert head(db)==(g,root)
        for id,v in snapshots[root].items():assert val(db,root,id)==enc(v)
        if step%20==0:
            rr=R.choice(list(snapshots))
            for id,v in snapshots[rr].items():assert val(db,rr,id)==enc(v)
    integrity(db)
    return {"operations":400,"accepted":accepted,"denied":denied,"op_counts":counts,"roots":len(snapshots)}
def races(d):
    db=fresh(d,"race.db");write_wins=revoke_wins=0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i in range(64):
            g,r=head(db)
            fs=[pool.submit(invoke,db,"put",g,1,"text",str(k),2,"text",str(k)) for k in range(4)]
            ps=[f.result() for f in fs];assert sorted(p.returncode for p in ps)==[0,1,1,1]
            gg,rr=head(db);assert gg==g+1 and val(db,rr,1)==val(db,rr,2)
        for i in range(64):
            t=call(db,"admin-issue",1,2);g,_=head(db)
            if i%2==0:
                w=pool.submit(invoke,db,"cap-put",g,1,"text","race",t);v=pool.submit(invoke,db,"admin-revoke",t)
            else:
                v=pool.submit(invoke,db,"admin-revoke",t);w=pool.submit(invoke,db,"cap-put",g,1,"text","race",t)
            w=w.result();v=v.result();assert v.returncode==0 and w.returncode in (0,1)
            with sqlite3.connect(db) as c:
                events=[x[0] for x in c.execute("SELECT e.action FROM authority_events e JOIN caps c ON e.cap_id=c.id WHERE c.token=? ORDER BY e.seq",(hashlib.sha256(t.encode()).hexdigest(),))]
            assert events==(["write","revoke"] if w.returncode==0 else ["revoke"])
            assert head(db)[0]==g+(w.returncode==0)
            write_wins+=w.returncode==0;revoke_wins+=w.returncode==1
    integrity(db);return {"four_writer_rounds":64,"writer_attempts":256,"revoke_races":64,"write_wins":write_wins,"revoke_wins":revoke_wins}
def crashes(d):
    db=fresh(d,"crash.db");old=new=ack=actual_kills=0
    for i in range(80):
        g,r=head(db);before=[val(db,r,j) for j in (1,2)]
        staged=i>=60;value=str(i+1)*100
        p=subprocess.Popen([EXE,os.fsencode(db),b"test-pause-put" if staged else b"put",str(g).encode(),b"1",b"text",value.encode(),b"2",b"text",value.encode()],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        try:
            if staged:
                assert select.select([p.stdout],[],[],10)[0] and p.stdout.readline().strip()==b"STAGED"
            else:time.sleep(R.uniform(0,0.009))
            if p.poll() is None:
                try:os.killpg(p.pid,signal.SIGKILL);actual_kills+=1
                except ProcessLookupError:pass
            p.communicate(timeout=10)
        finally:
            if p.poll() is None:os.killpg(p.pid,signal.SIGKILL);p.communicate(timeout=10)
        gg,rr=head(db);after=[val(db,rr,j) for j in (1,2)]
        if gg==g:assert after==before and p.returncode!=0;old+=1
        else:assert gg==g+1 and after==[enc(value)]*2 and not staged;new+=1
        if p.returncode==0:assert gg==g+1;ack+=1
        if staged:assert gg==g
        with sqlite3.connect(db) as c:assert c.execute("SELECT count(*) FROM versions").fetchone()[0]==2*gg
    integrity(db)
    return {"attempts":80,"random":60,"staged":20,"kill_signals":actual_kills,"old_complete":old,"new_complete":new,"acknowledged":ack}
def bounds(d):
    db=fresh(d,"bounds.db");g,r=head(db);n=0
    for x in ["-1","9223372036854775808","x"]:
        call(db,"put",g,x,"text","x",ok=False);n+=1
    for x in ["9223372036854775808","-9223372036854775809","1.5"]:
        call(db,"put",g,3,"int",x,ok=False);n+=1
    for m in [0,16,-1,"x"]:call(db,"admin-issue",1,m,ok=False);n+=1
    for t in ["","x","A"*64,"a"*63,"a"*65,"0"*64]:call(db,"cap-read",t,1,ok=False);n+=1
    call(db,"put",g,1,"text","x"*65537,ok=False);n+=1
    call(db,"put",g,1,"text","x"*65536);g,r=head(db);assert val(db,r,1)==enc("x"*65536);n+=1
    call(db,"put",g,3,"int","-9223372036854775808",4,"int","9223372036854775807");g,r=head(db);assert val(db,r,3)==enc("-9223372036854775808") and val(db,r,4)==enc("9223372036854775807");n+=1
    call(db,"put",g,*[z for i in range(5,38) for z in (i,"text","x")],ok=False);n+=1
    c=sqlite3.connect(db);c.execute("BEGIN IMMEDIATE")
    try:
        p=invoke(db,"put",g,1,"text","locked");assert p.returncode==1
    finally:c.rollback();c.close()
    assert head(db)==(g,r);n+=1
    with sqlite3.connect(db) as c:c.execute("UPDATE state SET generation=9223372036854775807")
    call(db,"put",9223372036854775807,1,"text","overflow",ok=False);call(db,"checkout",9223372036854775807,r,ok=False);assert head(db)==(9223372036854775807,r);n+=2
    integrity(db)
    return {"checks":n}
def malformed(d):
    db=fresh(d,"malformed.db")
    p=invoke(db,"put",1,1,"text",b"\xff")
    return {"exit":p.returncode,"panic":b"panicked" in p.stderr,"finding":p.returncode!=1 or b"panicked" in p.stderr}
def diagnostic(d):
    db=fresh(d,"diagnostic.db")
    with sqlite3.connect(db) as c:c.execute("INSERT INTO entries VALUES(9999,1,1)")
    p=invoke(db,"integrity");assert b"entries" in p.stdout+p.stderr
    return {"exit":p.returncode,"reports_violation":True,"finding":p.returncode!=1}
def growth(d):
    db=fresh(d,"growth.db");g,r=head(db)
    for i in range(100):
        call(db,"put",g,*[z for j in range(1,33) for z in (j,"text","v"+str(i))]);g,r=head(db)
    integrity(db)
    with sqlite3.connect(db) as c:
        rows=c.execute("SELECT count(*) FROM entries").fetchone()[0];versions=c.execute("SELECT count(*) FROM versions").fetchone()[0]
    return {"commits":100,"objects_per_commit":32,"version_rows":versions,"root_entry_rows":rows,"db_bytes":os.path.getsize(db)}
with tempfile.TemporaryDirectory() as d:
    for name,fn in [("differential",differential),("races",races),("crashes",crashes),("bounds",bounds),("growth",growth),("malformed",malformed),("diagnostic",diagnostic)]:
        phase(name,fn,d)
    t=sorted(times)
    print("SUMMARY",json.dumps({"phases":stats,"failures":failures,"cli_calls":len(t),"latency_ms":{"p50":round(statistics.median(t),3),"p95":round(t[int(.95*(len(t)-1))],3),"p99":round(t[int(.99*(len(t)-1))],3)}}),flush=True)
sys.exit(bool(failures))
