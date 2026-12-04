"""Matched SQLite syscall controls, disposable files, not a VM durability test."""
import json,os,pathlib,re,sqlite3,subprocess,sys
def worker(db,mode):
 c=sqlite3.connect(db,isolation_level=None)
 assert c.execute("PRAGMA journal_mode=DELETE").fetchone()==("delete",)
 c.execute("PRAGMA synchronous="+mode)
 assert c.execute("PRAGMA synchronous").fetchone()==((2 if mode=="FULL" else 3),)
 c.execute("BEGIN IMMEDIATE");c.execute("UPDATE t SET v=11 WHERE id=1");c.execute("COMMIT");c.close()
if sys.argv[1]=="worker":
 worker(*sys.argv[2:]);sys.exit()
tracer=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve()
assert out.is_dir()
results=[]
for mode in ("FULL","EXTRA"):
 d=out/mode;d.mkdir()
 db=d/"store"
 with sqlite3.connect(db) as c:
  c.execute("CREATE TABLE t(id INTEGER PRIMARY KEY,v INTEGER)")
  c.execute("INSERT INTO t VALUES(1,10)")
 log=d/"trace.txt"
 subprocess.run([str(tracer),"-yy","-s","256","-e","trace=openat,close,fdatasync,fsync,unlink,unlinkat","-o",str(log),sys.executable,__file__,"worker",str(db),mode],check=True)
 lines=log.read_text().splitlines()
 unlink=[i for i,l in enumerate(lines) if "unlink(" in l and str(db)+"-journal" in l and l.endswith("= 0")]
 assert len(unlink)==1
 sync=[l for l in lines if re.search(r"\b(?:f|fdata)sync\(",l)]
 after=[l for l in lines[unlink[0]+1:] if re.search(r"\b(?:f|fdata)sync\(",l)]
 directory=[l for l in after if f"<{d}>" in l and l.endswith("= 0")]
 assert len(directory)==(0 if mode=="FULL" else 1),(mode,directory)
 with sqlite3.connect(db) as c:
  assert c.execute("SELECT v FROM t").fetchall()==[(11,)]
  assert c.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
 result={"mode":mode,"sqlite":sqlite3.sqlite_version,"sync_calls":[l.replace(str(out),"<LAB>") for l in sync],"journal_unlink":lines[unlink[0]].replace(str(out),"<LAB>"),"post_unlink_dir_sync":len(directory),"integrity":"ok"}
 results.append(result);print(json.dumps(result),flush=True)
(out/"trace-results.json").write_text(json.dumps(results,indent=2)+"\n")
