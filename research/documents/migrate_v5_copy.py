#!/usr/bin/env python3
"""Offline v5 -> v6 copy migration research. Trusted operator, private fixture.
No in-place ALTER, no automatic switch or reverse migration. Source preserved.
Requires offline/quiescent source; caller controls parent directories.
"""
import argparse, os, pathlib, sqlite3, subprocess, tempfile
TABLES=("objects","versions","roots","entries","state","caps","authority_events","confidential","provenance","receipts")
OPTIONAL=("effect_meta","effects")
def connect(p,readonly=False):
 c=sqlite3.connect(p.as_uri()+"?mode=ro" if readonly else str(p),uri=readonly)
 c.execute("PRAGMA foreign_keys=ON")
 return c
def inventory(c):
 return dict(c.execute("SELECT name,type FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"))
def check(c,version):
 assert c.execute("PRAGMA application_id").fetchone()==(1396986447,)
 assert c.execute("PRAGMA user_version").fetchone()==(version,)
 assert c.execute("PRAGMA integrity_check").fetchone()==("ok",)
 assert not c.execute("PRAGMA foreign_key_check").fetchall()
def rows(c,t):
 # Deterministic complete row comparison, bounded synthetic experiment.
 return sorted(c.execute("SELECT * FROM "+t).fetchall(),key=repr)
def migrate(src,dst,old,new):
 assert src.is_file() and not src.is_symlink() and not dst.exists()
 assert src.resolve()!=dst.resolve()
 # Read-only coherent source snapshot. Offline precondition enforced by operator.
 with tempfile.TemporaryDirectory(prefix=".sedra-migration-",dir=dst.parent) as tmp:
  p=pathlib.Path(tmp)/"candidate.db"
  subprocess.run([new,str(p),"init"],check=True,capture_output=True,timeout=20)
  os.chmod(p,0o600)
  a=connect(src,True);b=connect(p)
  try:
   a.execute("BEGIN");check(a,5)
   inv=inventory(a)
   allowed=set(TABLES)|{"live_caps"}|set(OPTIONAL)
   assert set(inv)<=allowed and set(TABLES)|{"live_caps"}<=set(inv)
   assert all(inv[t]=="table" for t in TABLES)
   assert inv["live_caps"]=="view"
   assert all(t in inv for t in OPTIONAL) or all(t not in inv for t in OPTIONAL)
   # Validate original schema with pinned old initializer on a disposable copy
   # (not enough alone: exact trusted DDL comparison below).
   reference=pathlib.Path(tmp)/"v5-reference.db"
   subprocess.run([old,str(reference),"init"],check=True,capture_output=True,timeout=20)
   if "effects" in inv:subprocess.run([old,str(reference),"admin-effect-init"],check=True,capture_output=True,timeout=20)
   ref=connect(reference,True)
   ddl=lambda c:dict(c.execute("SELECT name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"))
   assert ddl(a)==ddl(ref),"unexpected source schema"
   ref.close()
   b.execute("PRAGMA journal_mode=DELETE");b.execute("PRAGMA synchronous=EXTRA")
   b.execute("BEGIN IMMEDIATE");b.execute("PRAGMA defer_foreign_keys=ON")
   b.execute("DELETE FROM state");b.execute("DELETE FROM roots")
   for t in TABLES:
    columns=[x[1] for x in a.execute("PRAGMA table_info("+t+")")]
    assert columns==[x[1] for x in b.execute("PRAGMA table_info("+t+")")]
    b.executemany("INSERT INTO "+t+" VALUES("+",".join("?" for _ in columns)+")",a.execute("SELECT * FROM "+t))
   if "effects" in inv:
    for t in OPTIONAL:
     sql=a.execute("SELECT sql FROM sqlite_master WHERE name=?",(t,)).fetchone()[0]
     b.execute(sql)
     columns=[x[1] for x in a.execute("PRAGMA table_info("+t+")")]
     b.executemany("INSERT INTO "+t+" VALUES("+",".join("?" for _ in columns)+")",a.execute("SELECT * FROM "+t))
   # Preserve AUTOINCREMENT watermarks, not just extant IDs.
   seq=a.execute("SELECT name,seq FROM sqlite_sequence").fetchall()
   b.execute("DELETE FROM sqlite_sequence");b.executemany("INSERT INTO sqlite_sequence VALUES(?,?)",seq)
   check(b,6)
   for t in TABLES+tuple(t for t in OPTIONAL if t in inv)+("live_caps","sqlite_sequence"):
    assert rows(a,t)==rows(b,t),t
   for t in ("doc_create","doc_segments","doc_parts","doc_receipts"):assert not rows(b,t)
   b.commit();check(b,6)
   counts={t:len(rows(b,t)) for t in TABLES}
  finally:
   a.close();b.close()
  # fsync candidate before publishing, no overwrite even if destination races.
  with p.open("rb") as f:os.fsync(f.fileno())
  os.link(p,dst)
  fd=os.open(dst.parent,os.O_RDONLY|os.O_DIRECTORY)
  try:os.fsync(fd)
  finally:os.close(fd)
 return counts
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("source",type=pathlib.Path);p.add_argument("destination",type=pathlib.Path);p.add_argument("--v5",required=True);p.add_argument("--v6",required=True);a=p.parse_args()
 print(migrate(a.source.resolve(),a.destination.absolute(),a.v5,a.v6))
