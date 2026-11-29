#!/usr/bin/env python3
"""Rebuild the public library from an explicitly reviewed local working tree."""
import hashlib
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
web=root/"website"
entries=json.loads((web/"library-manifest.json").read_text(encoding="utf-8"))
seen=set()
result=[]
for entry in entries:
    if set(entry)!={"id","title","kind","path"} or entry["id"] in seen:
        raise ValueError("invalid or duplicate catalog entry")
    seen.add(entry["id"])
    source=(root/entry["path"]).resolve()
    if not source.is_relative_to(root) or source.suffix!=".md" or not source.is_file():
        raise ValueError("invalid source: "+entry["path"])
    raw=source.read_bytes()
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    result.append(dict(entry,sha=blob,text=raw.decode("utf-8")))
(web/"library.json").write_text(json.dumps(result,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
print(f"Published {len(result)} document snapshots")
