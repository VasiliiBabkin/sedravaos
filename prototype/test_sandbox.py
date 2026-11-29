"""Isolated synthetic test, root harness only. No arbitrary guest code or persistent units."""
import os,sys,subprocess,tempfile,pathlib,pwd,grp,select,signal,time,uuid,shutil
assert os.geteuid()==0
exe,probe=map(lambda x:str(pathlib.Path(x).resolve()),sys.argv[1:3])
owner=61001
try:pwd.getpwuid(owner);raise AssertionError("UID assigned")
except KeyError:pass
try:grp.getgrgid(owner);raise AssertionError("GID assigned")
except KeyError:pass
for p in os.listdir("/proc"):
    if p.isdigit():
        try:assert os.stat("/proc/"+p).st_uid!=owner
        except FileNotFoundError:pass
identity=dict(user=owner,group=owner,extra_groups=[],umask=0o077)
def line(p):
    assert select.select([p.stdout],[],[],15)[0],"timeout"
    s=p.stdout.readline().strip()
    assert s,("unexpected EOF",p.poll())
    print(s,flush=True);return s
def stop(p):
    if p and p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
    if p:p.communicate(timeout=10)
with tempfile.TemporaryDirectory(dir="/tmp") as d:
    os.chmod(d,0o755)
    dbdir=d+"/db";ipc=d+"/ipc";root=d+"/root"
    for path,mode in [(dbdir,0o700),(ipc,0o711),(root,0o755)]:
        os.mkdir(path);os.chmod(path,mode)
    for path in [dbdir,ipc]:os.chown(path,owner,owner)
    for path in ["ipc","work","dev","proc","sys","tmp","var","run","home","etc"]:
        os.mkdir(root+"/"+path);os.chmod(root+"/"+path,0o755)
    shutil.copyfile(probe,root+"/probe");os.chmod(root+"/probe",0o755)
    db=dbdir+"/data.db";sock=ipc+"/broker.sock"
    def call(*a):
        p=subprocess.run([exe,db,*map(str,a)],capture_output=True,text=True,timeout=10,**identity)
        assert p.returncode==0,(a[0],p.stderr[:100]);return p.stdout.strip()
    call("init");call("put",0,1,"text","alpha",2,"text","secret");cap=call("admin-issue",1,1)
    # Host-only synthetic marker outside guest root, no host secret access.
    pathlib.Path(d+"/host-marker").write_text("synthetic")
    unit="sedra-lab-"+uuid.uuid4().hex[:12]
    props=["DynamicUser=yes","RootDirectory="+root,"BindReadOnlyPaths="+ipc+":/ipc","TemporaryFileSystem=/work:rw,size=1M,mode=1777","PrivateNetwork=yes","RestrictAddressFamilies=AF_UNIX","NoNewPrivileges=yes","CapabilityBoundingSet=","PrivateDevices=yes","ProtectSystem=strict","ProtectHome=yes","RestrictNamespaces=yes","SystemCallFilter=~@mount @raw-io @reboot @swap @debug","MemoryMax=64M","TasksMax=8","CPUQuota=25%","RuntimeMaxSec=20s","LimitNOFILE=32","LimitAS=64M","UMask=0077","KillMode=control-group"]
    def args(name,ps,*a):return ["systemd-run","--quiet","--wait","--collect","--pipe","--unit="+name,*[x for p in ps for x in ("-p",p)],"/probe",*a]
    p=b=None
    try:
        p=subprocess.Popen(args(unit,props,d+"/host-marker",db),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1,start_new_session=True)
        uid=int(line(p).split()[1]);assert uid not in (0,owner)
        b=subprocess.Popen([exe,db,"broker",sock,str(uid)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True,**identity)
        assert line(b)=="READY"
        p.stdin.write(cap+"\n");p.stdin.flush()
        # select with text buffering can miss already-buffered lines; use iterator until phase.
        for s in p.stdout:
            print(s.rstrip(),flush=True)
            if s.strip()=="PHASE revocation":break
        else:raise AssertionError("missing phase")
        call("admin-revoke",cap);p.stdin.write("continue\n");p.stdin.flush()
        out,err=p.communicate(timeout=25);print(out,end="");assert p.returncode==0,(p.returncode,err)
        assert "14 groups PASS" in out;assert call("integrity")=="ok"
    finally:
        subprocess.run(["systemctl","stop",unit],capture_output=True,timeout=10)
        stop(p);stop(b)
    # Test runtime limit on fixed synthetic spin, capped to 25% CPU.
    name=unit+"-limit";ps=[x for x in props if not x.startswith("RuntimeMaxSec=")]+["RuntimeMaxSec=2s"]
    t=time.monotonic()
    try:
        p=subprocess.run(args(name,ps,"spin"),capture_output=True,text=True,timeout=12)
        assert p.returncode!=0 and 1.5<time.monotonic()-t<10 and "SPINNING" in p.stdout,(p.returncode,p.stdout,p.stderr)
        print("PASS runtime deadline (nonzero exit)",p.returncode,flush=True)
    finally:subprocess.run(["systemctl","stop",name],capture_output=True,timeout=10)
print("15 groups PASS; no permanent accounts or service units")

