#!/usr/bin/env python3
"""Migration semantics: history, live authority, receipts, provenance, effect ledger.
All inputs are disposable, no source changes or service switch.
"""
import hashlib, pathlib, sqlite3, subprocess, sys, tempfile
from migrate_v5_copy import migrate
v5,v6=map(lambda p:str(pathlib.Path(p).resolve()),sys.argv[1:])
def call(exe,db,*args,ok=True):
 p=subprocess.run([exe,str(db),*map(str,args)],capture_output=True,timeout=20)
 assert (p.returncode==0)==ok,(args[0],p.stderr[:120])
 return p.stdout.decode().strip()
def ck(s):print("PASS",s,flush=True)
with tempfile.TemporaryDirectory() as d:
 d=pathlib.Path(d);src=d/"old.db";dst=d/"new.db"
 def old(*a,**kw):return call(v5,src,*a,**kw)
 def new(*a,**kw):return call(v6,dst,*a,**kw)
 old("init");old("put",0,1,"text","old",2,"int","1",3,"text","source",4,"text","target")
 a=old("admin-issue",1,15);b=old("cap-delegate",a,7);ind=old("admin-issue",1,7)
 sc=old("admin-issue",3,7);tc=old("admin-issue",4,7)
 req="12"*32;args=(req,1,1,"text","new",ind)
 assert old("cap-put-once",*args)=="COMMITTED|2"
 old("flow-copy",2,3,sc,4,tc);old("admin-classify",3);old("admin-revoke",a)
 old("admin-effect-init");eid="34"*32;old("effect-propose",eid,1,ind)
 old("checkout",3,2)
 before=src.read_bytes();head=old("head");assert head.startswith("4|")
 counts=migrate(src,dst,v5,v6);assert src.read_bytes()==before
 assert new("head")==head and new("integrity")=="ok";ck("complete copy, exact source bytes, identical head and integrity")
 assert new("cap-put-once",*args)=="COMMITTED|2" and new("head")==head
 assert new("cap-read",ind,1)=="text|6F6C64"
 for cap,obj in ((a,1),(b,1),(sc,3),(tc,4)):new("cap-read",cap,obj,ok=False)
 assert new("cap-history",ind,1,3)=="text|6E6577"
 assert new("admin-effect-status",eid)==old("admin-effect-status",eid)
 ck("old receipt, checkout, historical value, revocation, provenance and effect state preserved")
 old_target=dst.read_bytes();call(v5,dst,"head",ok=False);assert dst.read_bytes()==old_target
 try:migrate(src,dst,v5,v6)
 except AssertionError:pass
 else:raise AssertionError("overwrite accepted")
 assert dst.read_bytes()==old_target;ck("old kernel refuses candidate; no overwrite")
 new("admin-doc-namespace",9);new("admin-doc-issue",9,7)
 assert new("integrity")=="ok" and src.read_bytes()==before;ck("new document namespace independent of source")
 # Reject unexpected DDL, invalid version and broken foreign keys.
 bad=d/"bad.db";bad.write_bytes(before)
 with sqlite3.connect(bad) as c:c.execute("CREATE TABLE unexpected(x)")
 for name in ("bad","wrong","broken"):
  target=d/(name+"-out.db")
  if name!="bad":
   bad.write_bytes(before)
   with sqlite3.connect(bad) as c:
    if name=="wrong":c.execute("PRAGMA user_version=4")
    else:c.execute("UPDATE state SET root=99999")
  original=bad.read_bytes()
  try:migrate(bad,target,v5,v6)
  except (AssertionError,sqlite3.Error):pass
  else:raise AssertionError("invalid input accepted")
  assert not target.exists() and bad.read_bytes()==original
 ck("unexpected schema, wrong version and broken FK rejected without publishing")
 print("5 groups PASS",counts,flush=True)
