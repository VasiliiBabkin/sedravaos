"""Experimental trusted-operator launcher; never expose as a public API."""
import contextlib, os, pathlib, re, subprocess, uuid
@contextlib.contextmanager
def launch(root, ipc, mode="probe", marker="/host-marker"):
    if os.geteuid()!=0:raise PermissionError("trusted root operator required")
    root,ipc=map(pathlib.Path,(root,ipc))
    for p in (root,ipc):
        if not p.is_absolute() or p.resolve()!=p or not re.fullmatch(r"/[A-Za-z0-9_./-]+",str(p)):raise ValueError("invalid trusted path")
    binary=root/"guest"
    if root.stat().st_uid!=0 or root.stat().st_mode&0o022 or not binary.is_file() or binary.is_symlink() or binary.stat().st_uid!=0 or binary.stat().st_mode&0o022:raise ValueError("trusted root image required")
    if not (root/"ipc").is_dir() or not ipc.is_dir() or mode not in ("probe","spin"):raise ValueError("invalid fixture")
    unit="sedra-lab-"+uuid.uuid4().hex[:16]
    props=[
      "DynamicUser=yes",f"User={unit}",f"RootDirectory={root}",f"BindReadOnlyPaths={ipc}:/ipc",
      "ReadOnlyPaths=/","PrivateNetwork=yes","PrivateDevices=yes","NoNewPrivileges=yes",
      "CapabilityBoundingSet=","AmbientCapabilities=","RestrictAddressFamilies=AF_UNIX",
      "RestrictNamespaces=yes","RestrictSUIDSGID=yes","LockPersonality=yes",
      "MemoryDenyWriteExecute=yes","SystemCallArchitectures=native",
      "SystemCallFilter=~@mount @privileged @reboot @swap @raw-io @module @debug @obsolete clone clone3 fork vfork",
      "SystemCallErrorNumber=EPERM","ProtectProc=invisible","ProcSubset=pid",
      "TasksMax=4","MemoryMax=64M","LimitAS=67108864","LimitNOFILE=32",
      "CPUQuota=25%","RuntimeMaxSec=10s","TimeoutStopSec=1s","KillMode=control-group",
      "UMask=0077","WorkingDirectory=/"
    ]
    cmd=["systemd-run","--quiet","--wait","--pipe","--collect","--service-type=exec","--unit="+unit]
    for p in props:cmd.extend(["-p",p])
    p=subprocess.Popen(cmd+["/guest",mode,marker],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:yield unit,p
    finally:
        subprocess.run(["systemctl","stop",unit+".service"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,check=False)
        if p.poll() is None:p.kill()
        p.communicate(timeout=5)
