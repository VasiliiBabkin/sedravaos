#![deny(unsafe_code)]
#![deny(unsafe_op_in_unsafe_fn)]
#[allow(unsafe_code)]
mod sqlite;
#[cfg(target_os="linux")]
#[allow(unsafe_code)]
mod hash;
#[cfg(target_os="linux")]
#[allow(unsafe_code)]
mod broker;
#[cfg(target_os="linux")]
mod abi;
#[cfg(target_os="linux")]
mod effects;
mod flow;
#[cfg(target_os="linux")]
mod documents;
#[cfg(all(target_os="linux",vnext_fixture))]
mod vnext;
// R1 engineering spike: trusted CLI, not a capability boundary.
use std::{collections::HashSet, env, io::{self, Read, Write}};
type Res<T> = Result<T, String>;
const SCHEMA: &str = "
PRAGMA foreign_keys=ON;
BEGIN IMMEDIATE;
CREATE TEMP TABLE init_guard(ok INTEGER NOT NULL CHECK(ok=1));
INSERT INTO init_guard VALUES(CASE WHEN
 ((SELECT application_id FROM pragma_application_id)=0 AND (SELECT user_version FROM pragma_user_version)=0 AND NOT EXISTS(SELECT 1 FROM sqlite_master))
 OR ((SELECT application_id FROM pragma_application_id)=1396986447 AND (SELECT user_version FROM pragma_user_version)=6 AND (SELECT count(*) FROM sqlite_master WHERE name IN ('objects','versions','roots','entries','state','caps','authority_events','live_caps','receipts','confidential','provenance','doc_create','doc_segments','doc_parts','doc_receipts'))=15)
 THEN 1 ELSE 0 END);
CREATE TABLE IF NOT EXISTS objects(id INTEGER PRIMARY KEY CHECK(id>0), kind TEXT NOT NULL CHECK(kind IN ('text','int','manifest','segment')));
CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY AUTOINCREMENT, object_id INTEGER NOT NULL REFERENCES objects(id), payload BLOB NOT NULL, UNIQUE(id,object_id));
CREATE TABLE IF NOT EXISTS roots(id INTEGER PRIMARY KEY AUTOINCREMENT, parent INTEGER REFERENCES roots(id));
CREATE TABLE IF NOT EXISTS entries(root INTEGER REFERENCES roots(id), object_id INTEGER REFERENCES objects(id), version INTEGER NOT NULL, PRIMARY KEY(root,object_id), FOREIGN KEY(version,object_id) REFERENCES versions(id,object_id)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS state(singleton INTEGER PRIMARY KEY CHECK(singleton=1), generation INTEGER NOT NULL CHECK(generation>=0), root INTEGER NOT NULL REFERENCES roots(id));
CREATE TABLE IF NOT EXISTS caps(id INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT UNIQUE NOT NULL, object_id INTEGER NOT NULL REFERENCES objects(id), rights INTEGER NOT NULL CHECK(rights BETWEEN 1 AND 15), parent TEXT REFERENCES caps(token), depth INTEGER NOT NULL DEFAULT 0 CHECK(depth BETWEEN 0 AND 16), revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN(0,1)));
CREATE TABLE IF NOT EXISTS authority_events(seq INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL CHECK(action IN('write','revoke')), cap_id INTEGER NOT NULL REFERENCES caps(id));
CREATE TABLE IF NOT EXISTS confidential(object_id INTEGER PRIMARY KEY REFERENCES objects(id));
CREATE TABLE IF NOT EXISTS provenance(source INTEGER NOT NULL REFERENCES objects(id), target INTEGER NOT NULL REFERENCES objects(id), CHECK(source<>target), PRIMARY KEY(source,target)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS receipts(request_id TEXT PRIMARY KEY NOT NULL, digest TEXT NOT NULL, generation INTEGER NOT NULL CHECK(generation>0));
CREATE TABLE IF NOT EXISTS doc_create(cap_id INTEGER PRIMARY KEY REFERENCES caps(id));
CREATE TABLE IF NOT EXISTS doc_segments(segment INTEGER PRIMARY KEY REFERENCES objects(id), doc INTEGER NOT NULL REFERENCES objects(id));
CREATE TABLE IF NOT EXISTS doc_parts(manifest_version INTEGER NOT NULL REFERENCES versions(id), ordinal INTEGER NOT NULL CHECK(ordinal>=0 AND ordinal<31), segment INTEGER NOT NULL REFERENCES doc_segments(segment), PRIMARY KEY(manifest_version,ordinal), UNIQUE(manifest_version,segment));
CREATE TABLE IF NOT EXISTS doc_receipts(request_id TEXT PRIMARY KEY, digest TEXT NOT NULL, cap_id INTEGER NOT NULL REFERENCES caps(id), doc INTEGER NOT NULL REFERENCES objects(id), generation INTEGER NOT NULL, manifest_version INTEGER NOT NULL REFERENCES versions(id));
CREATE VIEW IF NOT EXISTS live_caps AS WITH RECURSIVE live(token,object_id,rights,depth) AS (
 SELECT token,object_id,rights,depth FROM caps WHERE parent IS NULL AND revoked=0 AND depth=0
 UNION ALL SELECT c.token,c.object_id,c.rights,c.depth FROM caps c JOIN live p ON c.parent=p.token WHERE c.revoked=0 AND c.depth=p.depth+1 AND c.depth<=16 AND c.object_id=p.object_id AND (c.rights & p.rights)=c.rights
) SELECT * FROM live;
INSERT INTO roots(id,parent) SELECT 1,NULL WHERE NOT EXISTS(SELECT 1 FROM state);
INSERT OR IGNORE INTO state VALUES(1,0,1);
PRAGMA application_id=1396986447;
PRAGMA user_version=6;
COMMIT;";
#[cfg(any(not(vnext_fixture),document_recheck_fixture))]
macro_rules! version_predicate { () => { "(SELECT application_id FROM pragma_application_id)=1396986447 AND (SELECT user_version FROM pragma_user_version)=6 AND (SELECT count(*) FROM sqlite_master WHERE name IN ('objects','versions','roots','entries','state','caps','authority_events','live_caps','receipts','confidential','provenance','doc_create','doc_segments','doc_parts','doc_receipts'))=15" }; }
#[cfg(not(vnext_fixture))]
const VERSION_GUARD: &str = concat!("CREATE TEMP TABLE schema_guard(ok INTEGER NOT NULL CHECK(ok=1)); INSERT INTO schema_guard VALUES(CASE WHEN ", version_predicate!(), " THEN 1 ELSE 0 END);\n");
#[cfg(vnext_fixture)]
const VERSION_GUARD: &str = "CREATE TEMP TABLE schema_guard(ok INTEGER NOT NULL CHECK(ok=1)); INSERT INTO schema_guard VALUES(CASE WHEN (SELECT application_id FROM pragma_application_id)=1396986447 AND (SELECT user_version FROM pragma_user_version)=7 AND (SELECT count(*) FROM sqlite_master WHERE name IN ('objects','versions','roots','entries','state','caps','authority_events','live_caps','receipts','confidential','provenance','doc_create','doc_segments','doc_parts','doc_receipts','vn_meta','vn_raw','vn_sessions','vn_grants'))=19 THEN 1 ELSE 0 END);";
#[cfg(document_recheck_fixture)]
const VERSION_PREDICATE: &str = version_predicate!();
const PREFIX: &str = "PRAGMA foreign_keys=ON; PRAGMA synchronous=FULL;\n";
const GUARD: &str = "CREATE TEMP TABLE guard(ok INTEGER NOT NULL CHECK(ok=1));\n";
fn num(s:&str)->Res<i64> { let n=s.parse::<i64>().map_err(|_|"invalid integer".to_string())?; if n<0 {return Err("negative integer".into())} Ok(n) }
fn hex(s:&str)->String { s.as_bytes().iter().map(|b|format!("{:02x}",b)).collect() }
fn execute(db:&str,sql:&str,paused:bool)->Res<String>{
    let conn=sqlite::Connection::open(db,sql==SCHEMA)?;
    conn.exec(PREFIX)?;
    let out=if sql==SCHEMA{conn.exec(sql)?}else{
        // Check the version while holding the same lock as the operation.
        conn.exec("BEGIN IMMEDIATE;")?;
        conn.exec(VERSION_GUARD)?;
        let body=sql.strip_prefix("BEGIN IMMEDIATE;");
        let result=conn.exec(body.unwrap_or(sql))?;
        if body.is_none(){conn.exec("COMMIT;")?;}
        result
    };
    if paused{
        println!("STAGED");io::stdout().flush().map_err(|e|e.to_string())?;
        let mut wait=String::new();let _=io::stdin().read_line(&mut wait);
        // Connection drop rolls back the uncommitted transaction.
        return Err("test transaction aborted".into())
    }
    Ok(out)
}
fn begin(expected:i64)->String{
    format!("BEGIN IMMEDIATE;\n{GUARD}INSERT INTO guard SELECT CASE WHEN generation={expected} AND generation<9223372036854775807 THEN 1 ELSE 0 END FROM state WHERE singleton=1;\nINSERT INTO guard VALUES((SELECT count(*) FROM state));\n")
}
fn put_sql(args:&[String],guarded:bool)->Res<(String,String)>{
    let width=if guarded {4} else {3};
    if args.len()<1+width || (args.len()-1)%width!=0 || args.len()>1+32*width {return Err("put GEN ID KIND VALUE [ID KIND VALUE ...]".into())}
    let expected=num(&args[0])?;
    let mut changes=Vec::new();let mut seen=HashSet::new();
    for ch in args[1..].chunks_exact(width) {
        let id=num(&ch[0])?;if id==0||!seen.insert(id){return Err("invalid or duplicate object id".into())}
        let kind=ch[1].as_str();let val=&ch[2];
        if val.len()>65536 {return Err("value too large".into())}
        let normalized=match kind {"text"=>val.clone(),"int"=>val.parse::<i64>().map_err(|_|"invalid int")?.to_string(),_=>return Err("unknown kind".into())};
        let cap=if guarded {Some(token(&ch[3])?)} else {None};
        changes.push((id,kind,hex(&normalized),cap));
    }
    let mut sql=begin(expected);
    let mut rights=String::new();
    sql.push_str("INSERT INTO roots(parent) SELECT root FROM state; CREATE TEMP TABLE target(root INTEGER); INSERT INTO target VALUES(last_insert_rowid()); INSERT INTO entries SELECT (SELECT root FROM target),object_id,version FROM entries WHERE root=(SELECT root FROM state);\n");
    for (id,kind,value,cap) in changes {
        if let Some(t)=cap {rights.push_str(&auth(&t,id,2));rights.push_str(&flow::public_guard(id));sql.push_str(&auth(&t,id,2));sql.push_str(&flow::public_guard(id));sql.push_str(&format!("INSERT INTO guard VALUES((SELECT count(*) FROM entries WHERE root=(SELECT root FROM state) AND object_id={id})); INSERT INTO authority_events(action,cap_id) SELECT 'write',id FROM caps WHERE token='{t}';\n"));}
        sql.push_str(&format!("INSERT OR IGNORE INTO objects VALUES({id},'{kind}'); INSERT INTO guard SELECT CASE WHEN kind='{kind}' THEN 1 ELSE 0 END FROM objects WHERE id={id}; INSERT INTO versions(object_id,payload) VALUES({id},X'{value}'); INSERT OR REPLACE INTO entries VALUES((SELECT root FROM target),{id},last_insert_rowid());\n"));
    }
    sql.push_str("UPDATE state SET root=(SELECT root FROM target),generation=generation+1;\n");
    Ok((sql,rights))
}
fn put(db:&str,args:&[String],paused:bool,guarded:bool)->Res<String>{
    let (mut sql,_)=put_sql(args,guarded)?;
    if !paused {sql.push_str("COMMIT;\n");}
    execute(db,&sql,paused)
}
fn put_once(db:&str,args:&[String],pause:bool)->Res<String>{
    if args.len()<2{return Err("request id required".into())}
    let id=&args[0];
    if id.len()!=64||!id.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)){return Err("invalid request id".into())}
    let (sql,rights)=put_sql(&args[1..],true)?;
    let mut canonical=b"sedra-cap-put-once-v1\0".to_vec();
    for a in &args[1..]{canonical.extend_from_slice(&(a.len() as u64).to_be_bytes());canonical.extend_from_slice(a.as_bytes());}
    let digest=sha256(&canonical)?;
    let conn=sqlite::Connection::open(db,false)?;
    conn.exec(PREFIX)?;
    conn.exec("BEGIN IMMEDIATE;")?;conn.exec(VERSION_GUARD)?;
    conn.exec(GUARD)?;conn.exec(&rights)?;
    let existing=conn.exec(&format!("SELECT digest,generation FROM receipts WHERE request_id='{id}';"))?;
    if !existing.is_empty(){
        let (stored,g)=existing.trim().split_once('|').ok_or("invalid receipt")?;
        if stored!=digest{return Err("request id conflict".into())}
        let generation=num(g)?;
        conn.exec("COMMIT;")?;
        return Ok(format!("COMMITTED|{generation}\n"))
    }
    conn.exec("INSERT INTO guard VALUES(CASE WHEN (SELECT count(*) FROM receipts)<4096 THEN 1 ELSE 0 END);")?;
    let prefix=format!("BEGIN IMMEDIATE;\n{GUARD}");
    conn.exec(sql.strip_prefix(&prefix).ok_or("unexpected write prefix")?)?;
    conn.exec(&format!("INSERT INTO receipts SELECT '{id}','{digest}',generation FROM state;"))?;
    let generation=num(conn.exec("SELECT generation FROM state;")?.trim())?;
    if pause{
        println!("STAGED");io::stdout().flush().map_err(|e|e.to_string())?;
        let mut line=String::new();let _=io::stdin().read_line(&mut line);
        return Err("test transaction aborted".into())
    }
    conn.exec("COMMIT;")?;
    Ok(format!("COMMITTED|{generation}\n"))
}
// R=1 W=2 HISTORY=4 DELEGATE=8. The trusted CLI is NOT a sandbox.
fn token(s:&str)->Res<String>{
    if s.len()!=64 || !s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)){return Err("invalid capability".into())}
    sha256(s.as_bytes())
}
#[cfg(target_os="linux")]
fn sha256(bytes:&[u8])->Res<String>{hash::digest(bytes)}
#[cfg(not(target_os="linux"))]
fn sha256(bytes:&[u8])->Res<String>{
    use std::process::{Command,Stdio};
    let mut c=Command::new("/usr/bin/sha256sum").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn().map_err(|e|e.to_string())?;
    let mut input=c.stdin.take().ok_or("hash stdin")?;
    if let Err(e)=input.write_all(bytes){let _=c.kill();let _=c.wait();return Err(e.to_string())}
    drop(input);
    let out=c.wait_with_output().map_err(|e|e.to_string())?;
    if !out.status.success(){return Err("hash failed".into())}
    let text=String::from_utf8(out.stdout).map_err(|_|"invalid hash output")?;
    let hash=text.split_whitespace().next().ok_or("missing hash")?;
    if hash.len()!=64 || !hash.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)){return Err("invalid hash output".into())}
    Ok(hash.to_owned())
}
fn fresh()->Res<String>{
    let mut b=[0u8;32];
    std::fs::File::open("/dev/urandom").and_then(|mut f|f.read_exact(&mut b)).map_err(|e|e.to_string())?;
    Ok(b.iter().map(|x|format!("{x:02x}")).collect())
}
fn mask(s:&str)->Res<i64>{let m=num(s)?;if !(1..=15).contains(&m){return Err("invalid rights mask".into())}Ok(m)}
fn auth_count(t:&str,id:i64,m:i64)->String{
    format!("(SELECT count(*) FROM live_caps WHERE token='{t}' AND object_id={id} AND (rights & {m})={m})")
}
fn auth(t:&str,id:i64,m:i64)->String{
    format!("INSERT INTO guard VALUES({});\n",auth_count(t,id,m))
}
fn issue(db:&str,id:i64,m:i64)->Res<String>{
    let raw=fresh()?; let t=token(&raw)?;
    execute(db,&format!("BEGIN IMMEDIATE; {GUARD} INSERT INTO guard VALUES(CASE WHEN (SELECT count(*) FROM caps)<4096 THEN 1 ELSE 0 END); INSERT INTO caps(token,object_id,rights) VALUES('{t}',{id},{m}); COMMIT;"),false)?;
    Ok(format!("{raw}\n"))
}
fn delegate(db:&str,p:&str,m:i64)->Res<String>{
    let p=token(p)?; let raw=fresh()?; let t=token(&raw)?;
    execute(db,&format!("BEGIN IMMEDIATE; {GUARD} INSERT INTO guard VALUES((SELECT count(*) FROM live_caps WHERE token='{p}' AND (rights & 8)=8 AND (rights & {m})={m} AND depth<16)); INSERT INTO guard VALUES(CASE WHEN (SELECT count(*) FROM caps)<4096 THEN 1 ELSE 0 END); INSERT INTO caps(token,object_id,rights,parent,depth) SELECT '{t}',object_id,{m},token,depth+1 FROM live_caps WHERE token='{p}'; COMMIT;"),false)?;
    Ok(format!("{raw}\n"))
}
fn revoke(db:&str,t:&str)->Res<String>{
    let t=token(t)?;
    execute(db,&format!("BEGIN IMMEDIATE; {GUARD} INSERT INTO guard VALUES((SELECT count(*) FROM caps WHERE token='{t}' AND revoked=0)); UPDATE caps SET revoked=1 WHERE token='{t}'; INSERT INTO authority_events(action,cap_id) SELECT 'revoke',id FROM caps WHERE token='{t}'; COMMIT;"),false)
}
#[cfg(target_os="linux")]
fn cap_read_snapshot(db:&str,t:&str,id:i64,root:Option<i64>)->Res<String>{
    let t=token(t)?;
    let (selector,m)=match root {Some(r)=>(r.to_string(),5),None=>("(SELECT root FROM state)".into(),1)};
    execute(db,&format!("BEGIN IMMEDIATE; {GUARD} {} {} INSERT INTO guard VALUES((SELECT count(*) FROM entries WHERE root={selector} AND object_id={id})); SELECT (SELECT generation FROM state),o.kind,hex(v.payload) FROM entries e JOIN versions v ON v.id=e.version JOIN objects o ON o.id=e.object_id WHERE e.root={selector} AND e.object_id={id}; COMMIT;",auth(&t,id,m),flow::public_guard(id)),false)
}
fn cap_read(db:&str,t:&str,id:i64,root:Option<i64>)->Res<String>{
    let t=token(t)?;
    let (selector,m)=match root {Some(r)=>(r.to_string(),5),None=>("(SELECT root FROM state)".into(),1)};
    execute(db,&format!("BEGIN IMMEDIATE; {GUARD} {} {} INSERT INTO guard VALUES((SELECT count(*) FROM entries WHERE root={selector} AND object_id={id})); SELECT o.kind,hex(v.payload) FROM entries e JOIN versions v ON v.id=e.version JOIN objects o ON o.id=e.object_id WHERE e.root={selector} AND e.object_id={id}; COMMIT;",auth(&t,id,m),flow::public_guard(id)),false)
}
// Pipe-only guest-shaped request transport. Not an authentication/isolation boundary.
fn request()->Res<Vec<String>>{
    const LIMIT:u64=4_300_000;
    let mut bytes=Vec::new();
    io::stdin().take(LIMIT+1).read_to_end(&mut bytes).map_err(|e|e.to_string())?;
    if bytes.len() as u64>LIMIT{return Err("request too large".into())}
    parse_request(&bytes)
}
fn parse_request(bytes:&[u8])->Res<Vec<String>>{
    if bytes.len()>4_300_000{return Err("request too large".into())}
    let text=std::str::from_utf8(bytes).map_err(|_|"invalid request encoding")?;
    let mut lines=text.split_terminator('\n');
    let cmd=lines.next().ok_or("missing command")?;
    if !matches!(cmd,"cap-read"|"cap-history"|"cap-put"|"cap-delegate"|"cap-put-once"|"effect-propose"|"flow-copy"){return Err("request command denied".into())}
    let mut fields=vec![cmd.to_owned()];
    for line in lines{
        if fields.len()>=131 || line.len()>131072 || line.len()%2!=0 || !line.bytes().all(|b|b.is_ascii_hexdigit()){return Err("invalid request field".into())}
        let value=(0..line.len()).step_by(2).map(|i|u8::from_str_radix(&line[i..i+2],16).map_err(|_|"invalid hex")).collect::<Result<Vec<_>,_>>()?;
        fields.push(String::from_utf8(value).map_err(|_|"invalid request UTF-8")?);
    }
    Ok(fields)
}
#[cfg(target_os="linux")]
fn guest_dispatch(db:&str,body:&[u8])->Res<String>{
    let req=parse_request(body)?;let p=&req[1..];
    match req[0].as_str(){
      #[cfg(target_os="linux")]
      "effect-propose"=>effects::propose(db,p),
      "flow-copy"=>flow::copy(db,p),
      "cap-put-once"=>put_once(db,p,false),
      "cap-put"=>put(db,p,false,true),
      "cap-delegate" if p.len()==2=>delegate(db,&p[0],mask(&p[1])?),
      "cap-read" if p.len()==2=>cap_read(db,&p[0],num(&p[1])?,None),
      "cap-history" if p.len()==3=>cap_read(db,&p[0],num(&p[1])?,Some(num(&p[2])?)),
      _=>Err("request denied".into())
    }
}
fn run()->Res<String>{
    let a:Vec<String>=env::args_os().skip(1).map(|arg|arg.into_string().map_err(|_|"invalid UTF-8 argument".to_owned())).collect::<Res<Vec<_>>>()?; if a.len()<2{return Err("store DB COMMAND [ARGS]".into())}
    let db=&a[0]; let req;
    let (cmd,p)=if a[1]=="request" && a.len()==2 {req=request()?; (req[0].as_str(),&req[1..])} else {(a[1].as_str(),&a[2..])};
    // File path and DB ownership are trusted administrative inputs in this spike.
    match cmd {
      #[cfg(target_os="linux")]
      "broker" if p.len()==2=>broker::serve(db,&p[0],p[1].parse::<u32>().map_err(|_|"invalid uid")?,false),
      #[cfg(target_os="linux")]
      "broker-observe" if p.len()==2=>broker::serve(db,&p[0],p[1].parse::<u32>().map_err(|_|"invalid uid")?,true),
      #[cfg(target_os="linux")]
      "admin-effect-init" if p.is_empty()=>effects::init(db),
      #[cfg(target_os="linux")]
      "admin-effect-policy" if p.len()==1=>effects::policy(db,&p[0]),
      #[cfg(target_os="linux")]
      "admin-effect-approve" if p.len()==1=>effects::approve(db,&p[0]),
      #[cfg(target_os="linux")]
      "admin-effect-status" if p.len()==1=>effects::status(db,&p[0]),
      #[cfg(target_os="linux")]
      "admin-effect-dispatch" if p.len()==1=>effects::dispatch(db,&p[0],0),
      #[cfg(target_os="linux")]
      "test-effect-before" if p.len()==1=>effects::dispatch(db,&p[0],1),
      #[cfg(target_os="linux")]
      "test-effect-after" if p.len()==1=>effects::dispatch(db,&p[0],2),
      "admin-classify" if p.len()==1=>flow::classify(db,&p[0]),
      #[cfg(target_os="linux")]
      "admin-doc-namespace" if p.len()==1=>documents::namespace(db,num(&p[0])?),
      #[cfg(target_os="linux")]
      "admin-doc-issue" if p.len()==2=>documents::issue(db,num(&p[0])?,mask(&p[1])?),
      "test-once-pause"=>put_once(db,p,true),
      "init" if p.is_empty()=>execute(db,SCHEMA,false),
      "head" if p.is_empty()=>execute(db,"SELECT generation,root FROM state;",false),
      "put"=>put(db,p,false,false),
      #[cfg(target_os="linux")]
      "effect-propose"=>effects::propose(db,p),
      "flow-copy"=>flow::copy(db,p),
      "cap-put-once"=>put_once(db,p,false),
      "cap-put"=>put(db,p,false,true),
      "admin-issue" if p.len()==2=>issue(db,num(&p[0])?,mask(&p[1])?),
      "cap-delegate" if p.len()==2=>delegate(db,&p[0],mask(&p[1])?),
      "admin-revoke" if p.len()==1=>revoke(db,&p[0]),
      "cap-read" if p.len()==2=>cap_read(db,&p[0],num(&p[1])?,None),
      "cap-history" if p.len()==3=>cap_read(db,&p[0],num(&p[1])?,Some(num(&p[2])?)),
      "test-pause-put"=>put(db,p,true,false),
      "test-pause-after-commit"=>{put(db,p,false,false)?;println!("COMMITTED");io::stdout().flush().map_err(|e|e.to_string())?;let mut wait=String::new();let _=io::stdin().read_line(&mut wait);Ok(String::new())},
      #[cfg(vnext_fixture)]
      "vnext-init" if p.is_empty()=>vnext::init(db),
      #[cfg(vnext_fixture)]
      "vnext-admit" if p.len()==1=>vnext::admit(db,num(&p[0])?),
      #[cfg(vnext_fixture)]
      "vnext-session"=>vnext::session(db,p),
      #[cfg(vnext_fixture)]
      "vnext-revoke-session" if p.len()==1=>vnext::revoke_session(db,&p[0]),
      #[cfg(vnext_fixture)]
      "checkout" if p.len()==2=>vnext::checkout(db,num(&p[0])?,num(&p[1])?),
      #[cfg(not(vnext_fixture))]
      "checkout" if p.len()==2=>{let gen=num(&p[0])?;let root=num(&p[1])?;execute(db,&format!("{}INSERT INTO guard VALUES((SELECT count(*) FROM roots WHERE id={root}));UPDATE state SET root={root},generation=generation+1;COMMIT;",begin(gen)),false)},
      "read" if p.len()==2=>{let root=num(&p[0])?;let id=num(&p[1])?;execute(db,&format!("{GUARD}INSERT INTO guard VALUES((SELECT count(*) FROM entries WHERE root={root} AND object_id={id}));SELECT o.kind,hex(v.payload) FROM entries e JOIN versions v ON v.id=e.version JOIN objects o ON o.id=e.object_id WHERE e.root={root} AND e.object_id={id};"),false)},
      "integrity" if p.is_empty()=>{let result=execute(db,"PRAGMA integrity_check; PRAGMA foreign_key_check;",false)?;if result.trim()!="ok"{return Err(format!("integrity check failed: {result}"))}Ok(result)},
      _=>Err("unknown command or wrong arguments".into())
    }
}
fn main(){match run(){Ok(s)=>print!("{s}"),Err(e)=>{eprintln!("{e}");std::process::exit(1)}}}
