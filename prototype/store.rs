#![forbid(unsafe_code)]
// R1 engineering spike: trusted CLI, not a capability boundary.
use std::{collections::HashSet, env, io::{self, BufRead, BufReader, Write}, process::{Command, Stdio}};
type Res<T> = Result<T, String>;
const SCHEMA: &str = "
PRAGMA foreign_keys=ON;
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS objects(id INTEGER PRIMARY KEY CHECK(id>0), kind TEXT NOT NULL CHECK(kind IN ('text','int')));
CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY AUTOINCREMENT, object_id INTEGER NOT NULL REFERENCES objects(id), payload BLOB NOT NULL, UNIQUE(id,object_id));
CREATE TABLE IF NOT EXISTS roots(id INTEGER PRIMARY KEY AUTOINCREMENT, parent INTEGER REFERENCES roots(id));
CREATE TABLE IF NOT EXISTS entries(root INTEGER REFERENCES roots(id), object_id INTEGER REFERENCES objects(id), version INTEGER NOT NULL, PRIMARY KEY(root,object_id), FOREIGN KEY(version,object_id) REFERENCES versions(id,object_id)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS state(singleton INTEGER PRIMARY KEY CHECK(singleton=1), generation INTEGER NOT NULL CHECK(generation>=0), root INTEGER NOT NULL REFERENCES roots(id));
INSERT INTO roots(id,parent) SELECT 1,NULL WHERE NOT EXISTS(SELECT 1 FROM state);
INSERT OR IGNORE INTO state VALUES(1,0,1);
COMMIT;";
const PREFIX: &str = "PRAGMA foreign_keys=ON; PRAGMA synchronous=FULL;\n";
const GUARD: &str = "CREATE TEMP TABLE guard(ok INTEGER NOT NULL CHECK(ok=1));\n";
fn num(s:&str)->Res<i64> { let n=s.parse::<i64>().map_err(|_|"invalid integer".to_string())?; if n<0 {return Err("negative integer".into())} Ok(n) }
fn hex(s:&str)->String { s.as_bytes().iter().map(|b|format!("{:02x}",b)).collect() }
fn child(db:&str)->Res<std::process::Child> {
    Command::new("/usr/bin/sqlite3").args(["-batch","-bail","-init","/dev/null","-cmd",".timeout 5000","--",db])
      .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn().map_err(|e|e.to_string())
}
fn execute(db:&str,sql:&str,paused:bool)->Res<String>{
    let mut c=child(db)?;
    let mut input=c.stdin.take().ok_or("stdin")?;
    let write_result=(||->io::Result<()> {
        input.write_all(PREFIX.as_bytes())?; input.write_all(sql.as_bytes())?; input.write_all(b"\n")?;
        if paused {input.write_all(b".print STAGED\n")?;input.flush()?;}
        Ok(())
    })();
    if let Err(e)=write_result {let _=c.kill();let _=c.wait();return Err(e.to_string())}
    if paused {
       let mut reader=BufReader::new(c.stdout.take().ok_or("stdout")?);
       let mut line=String::new();
       if reader.read_line(&mut line).map_err(|e|e.to_string())?==0 || line.trim()!="STAGED" {
          drop(input);let _=c.kill();let _=c.wait();return Err("staging failed".into())
       }
       println!("STAGED");io::stdout().flush().map_err(|e|e.to_string())?;
       // Deliberate test-only failpoint. EOF or any input aborts, never commits.
       let mut wait=String::new(); let _=io::stdin().read_line(&mut wait);
       drop(input);let _=c.kill();let _=c.wait();return Err("test transaction aborted".into())
    }
    drop(input);
    let out=c.wait_with_output().map_err(|e|e.to_string())?;
    if !out.status.success(){return Err("SQLite rejected operation (constraint, conflict or I/O failure)".into())}
    String::from_utf8(out.stdout).map_err(|e|e.to_string())
}
fn begin(expected:i64)->String{
    format!("BEGIN IMMEDIATE;\n{GUARD}INSERT INTO guard SELECT CASE WHEN generation={expected} AND generation<9223372036854775807 THEN 1 ELSE 0 END FROM state WHERE singleton=1;\nINSERT INTO guard VALUES((SELECT count(*) FROM state));\n")
}
fn put(db:&str,args:&[String],paused:bool)->Res<String>{
    if args.len()<4 || (args.len()-1)%3!=0 || args.len()>97 {return Err("put GEN ID KIND VALUE [ID KIND VALUE ...]".into())}
    let expected=num(&args[0])?;
    let mut changes=Vec::new();let mut seen=HashSet::new();
    for ch in args[1..].chunks_exact(3) {
        let id=num(&ch[0])?;if id==0||!seen.insert(id){return Err("invalid or duplicate object id".into())}
        let kind=ch[1].as_str();let val=&ch[2];
        if val.len()>65536 {return Err("value too large".into())}
        let normalized=match kind {"text"=>val.clone(),"int"=>val.parse::<i64>().map_err(|_|"invalid int")?.to_string(),_=>return Err("unknown kind".into())};
        changes.push((id,kind,hex(&normalized)));
    }
    let mut sql=begin(expected);
    sql.push_str("INSERT INTO roots(parent) SELECT root FROM state; CREATE TEMP TABLE target(root INTEGER); INSERT INTO target VALUES(last_insert_rowid()); INSERT INTO entries SELECT (SELECT root FROM target),object_id,version FROM entries WHERE root=(SELECT root FROM state);\n");
    for (id,kind,value) in changes {
        sql.push_str(&format!("INSERT OR IGNORE INTO objects VALUES({id},'{kind}'); INSERT INTO guard SELECT CASE WHEN kind='{kind}' THEN 1 ELSE 0 END FROM objects WHERE id={id}; INSERT INTO versions(object_id,payload) VALUES({id},X'{value}'); INSERT OR REPLACE INTO entries VALUES((SELECT root FROM target),{id},last_insert_rowid());\n"));
    }
    sql.push_str("UPDATE state SET root=(SELECT root FROM target),generation=generation+1;\n");
    if !paused {sql.push_str("COMMIT;\n");}
    execute(db,&sql,paused)
}
fn run()->Res<String>{
    let a:Vec<String>=env::args().skip(1).collect(); if a.len()<2{return Err("store DB COMMAND [ARGS]".into())}
    let db=&a[0];let cmd=a[1].as_str();let p=&a[2..];
    // File path and DB ownership are trusted administrative inputs in this spike.
    match cmd {
      "init" if p.is_empty()=>execute(db,SCHEMA,false),
      "head" if p.is_empty()=>execute(db,"SELECT generation,root FROM state;",false),
      "put"=>put(db,p,false),
      "test-pause-put"=>put(db,p,true),
      "checkout" if p.len()==2=>{let gen=num(&p[0])?;let root=num(&p[1])?;execute(db,&format!("{}INSERT INTO guard VALUES((SELECT count(*) FROM roots WHERE id={root}));UPDATE state SET root={root},generation=generation+1;COMMIT;",begin(gen)),false)},
      "read" if p.len()==2=>{let root=num(&p[0])?;let id=num(&p[1])?;execute(db,&format!("{GUARD}INSERT INTO guard VALUES((SELECT count(*) FROM entries WHERE root={root} AND object_id={id}));SELECT o.kind,hex(v.payload) FROM entries e JOIN versions v ON v.id=e.version JOIN objects o ON o.id=e.object_id WHERE e.root={root} AND e.object_id={id};"),false)},
      "integrity" if p.is_empty()=>execute(db,"PRAGMA integrity_check; PRAGMA foreign_key_check;",false),
      _=>Err("unknown command or wrong arguments".into())
    }
}
fn main(){match run(){Ok(s)=>print!("{s}"),Err(e)=>{eprintln!("{e}");std::process::exit(1)}}}
