#!/usr/bin/env python3
"""SR-006A. Instrument a private COPY of pinned v5; never deploy it.
All logs are numeric timing only. Read SQL split into stages within same lock.
Build normal and instrumented binaries; compare same synthetic broker workload.
"""
import pathlib, shutil, subprocess, sys
source,out=map(lambda x:pathlib.Path(x).resolve(),sys.argv[1:])
assert not out.exists()
shutil.copytree(source,out)
def patch(path,changes):
 p=out/path;s=p.read_text()
 for a,b in changes:
  assert s.count(a)==1,(path,a[:80],s.count(a))
  s=s.replace(a,b)
 p.write_text(s)
patch("store.rs",[
 ('type Res<T> = Result<T, String>;', '''type Res<T> = Result<T, String>;
fn sr<T>(name:&str,f:impl FnOnce()->T)->T{
 let t=std::time::Instant::now();let x=f();
 eprintln!("SR {} {}",name,t.elapsed().as_nanos());x
}'''),
 ('let (sql,rights)=put_sql(&args[1..],true)?;', 'let (sql,rights)=sr("prepare",||put_sql(&args[1..],true))?;'),
 ('let digest=sha256(&canonical)?;\n    let conn=sqlite::Connection::open(db,false)?;\n    conn.exec(PREFIX)?;\n    conn.exec("BEGIN IMMEDIATE;")?;conn.exec(VERSION_GUARD)?;\n    conn.exec(GUARD)?;conn.exec(&rights)?;', '''let digest=sr("fingerprint",||sha256(&canonical))?;
    let conn=sr("open",||sqlite::Connection::open(db,false))?;
    sr("setup",||->Res<()>{conn.exec(PREFIX)?;conn.exec("BEGIN IMMEDIATE;")?;conn.exec(VERSION_GUARD)?;conn.exec(GUARD)?;Ok(())})?;
    sr("auth",||conn.exec(&rights))?;'''),
 ('let existing=conn.exec(&format!("SELECT digest,generation FROM receipts WHERE request_id=\'{id}\';"))?;', 'let existing=sr("receipt_lookup",||conn.exec(&format!("SELECT digest,generation FROM receipts WHERE request_id=\'{id}\';")))?;'),
 ('conn.exec("COMMIT;")?;\n        return Ok(format!("COMMITTED|{generation}\\n"))', 'sr("commit",||conn.exec("COMMIT;"))?;\n        return Ok(format!("COMMITTED|{generation}\\n"))'),
 ('conn.exec(sql.strip_prefix(&prefix).ok_or("unexpected write prefix")?)?;\n    conn.exec(&format!("INSERT INTO receipts SELECT \'{id}\',\'{digest}\',generation FROM state;"))?;\n    let generation=num(conn.exec("SELECT generation FROM state;")?.trim())?;', '''sr("history_sql",||conn.exec(sql.strip_prefix(&prefix).ok_or("unexpected write prefix")?))?;
    let generation=sr("receipt_insert",||->Res<i64>{conn.exec(&format!("INSERT INTO receipts SELECT '{id}','{digest}',generation FROM state;"))?;num(conn.exec("SELECT generation FROM state;")?.trim())})?;'''),
 ('conn.exec("COMMIT;")?;\n    Ok(format!("COMMITTED|{generation}\\n"))', 'sr("commit",||conn.exec("COMMIT;"))?;\n    Ok(format!("COMMITTED|{generation}\\n"))'),
 ('''execute(db,&format!("BEGIN IMMEDIATE; {GUARD} {} {} INSERT INTO guard VALUES((SELECT count(*) FROM entries WHERE root={selector} AND object_id={id})); SELECT (SELECT generation FROM state),o.kind,hex(v.payload) FROM entries e JOIN versions v ON v.id=e.version JOIN objects o ON o.id=e.object_id WHERE e.root={selector} AND e.object_id={id}; COMMIT;",auth(&t,id,m),flow::public_guard(id)),false)''',
 '''let conn=sr("open",||sqlite::Connection::open(db,false))?;
    sr("setup",||->Res<()>{conn.exec(PREFIX)?;conn.exec("BEGIN IMMEDIATE;")?;conn.exec(VERSION_GUARD)?;conn.exec(GUARD)?;Ok(())})?;
    sr("auth",||conn.exec(&format!("{} {}",auth(&t,id,m),flow::public_guard(id))))?;
    let result=sr("read_sql",||conn.exec(&format!("INSERT INTO guard VALUES((SELECT count(*) FROM entries WHERE root={selector} AND object_id={id})); SELECT (SELECT generation FROM state),o.kind,hex(v.payload) FROM entries e JOIN versions v ON v.id=e.version JOIN objects o ON o.id=e.object_id WHERE e.root={selector} AND e.object_id={id};")))?;
    sr("commit",||conn.exec("COMMIT;"))?;Ok(result)''')
])
patch("abi.rs",[
 ('match decode(body){Err(Error::Invalid)', 'match crate::sr("decode",||decode(body)){Err(Error::Invalid)'),
 ('Request::Read{object,cap,root}=>value_response(&cap_read_snapshot(db,&cap,object,root)?),','Request::Read{object,cap,root}=>{let raw=cap_read_snapshot(db,&cap,object,root)?;crate::sr("encode",||value_response(&raw))},')
])
patch("broker.rs",[
 ('if peer(s)?!=guest','eprintln!("SR_BEGIN");let total=Instant::now();\n    if crate::sr("peer",||peer(s))?!=guest'),
 ('let deadline=Instant::now()+TIME;', 'let ingress=Instant::now();let deadline=Instant::now()+TIME;'),
 ('// One frame per connection;', 'eprintln!("SR ingress {}",ingress.elapsed().as_nanos());\n    // One frame per connection;'),
 ('s.write_all(&[status]).and_then(|_|s.write_all(&length.to_be_bytes())).and_then(|_|s.write_all(&answer)).map_err(|_|"response failed".into())','let result=crate::sr("response",||s.write_all(&[status]).and_then(|_|s.write_all(&length.to_be_bytes())).and_then(|_|s.write_all(&answer)).map_err(|_|"response failed".into()));eprintln!("SR total {}",total.elapsed().as_nanos());eprintln!("SR_END");result')
])
subprocess.run(["rustc","--edition=2021","-D","warnings","-O",str(out/"store.rs"),"-o",str(out.parent/"profile")],check=True)
