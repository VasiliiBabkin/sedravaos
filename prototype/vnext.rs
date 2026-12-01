//! VNEXT-002 research-only point-set broker, not a public ABI.
//! Single store/branch, synthetic session bearer, admitted unconstrained int objects.
//! Volatile snapshots; no receipt/ACK, crash recovery of state only.
use crate::{Res,sqlite,GUARD,PREFIX,VERSION_GUARD,num,token,fresh,flow,hex};
use std::{collections::{BTreeMap,HashMap},sync::{Mutex,OnceLock},time::{Instant,Duration}};
const LIMIT:usize=16;
const TOKENS:usize=32;
const TTL:Duration=Duration::from_secs(60);
#[derive(Clone)]
struct Read{version:i64,value:i64}
struct Snap{session:String,store:String,inc:i64,reads:BTreeMap<i64,Read>,expiry:Instant}
static SNAPS:OnceLock<Mutex<HashMap<String,Snap>>>=OnceLock::new();
fn guard(c:&sqlite::Connection,p:&str)->Res<()>{c.exec(&format!("INSERT INTO guard VALUES(CASE WHEN {p} THEN 1 ELSE 0 END);"))?;Ok(())}
fn one(c:&sqlite::Connection,q:&str)->Res<String>{
 let s=c.exec(q)?;let v=s.strip_suffix('\n').ok_or("row")?;
 if v.contains('\n'){return Err("multiple rows".into())}Ok(v.into())
}
fn integer(c:&sqlite::Connection,q:&str)->Res<i64>{num(&one(c,q)?)}
fn tx(db:&str)->Res<sqlite::Connection>{
 let c=sqlite::Connection::open(db,false)?;c.exec(PREFIX)?;c.exec("BEGIN IMMEDIATE;")?;c.exec(VERSION_GUARD)?;c.exec(GUARD)?;Ok(c)
}
fn meta(c:&sqlite::Connection)->Res<(String,i64)>{
 let s=one(c,"SELECT instance,incarnation FROM vn_meta WHERE id=1;")?;
 let (a,b)=s.split_once('|').ok_or("meta")?;
 if a.len()!=64||!a.bytes().all(|x|x.is_ascii_hexdigit()){return Err("instance".into())}Ok((a.into(),num(b)?))
}
pub fn init(db:&str)->Res<String>{
 let c=sqlite::Connection::open(db,false)?;c.exec(PREFIX)?;c.exec("BEGIN IMMEDIATE;")?;c.exec(GUARD)?;
 guard(&c,"(SELECT application_id FROM pragma_application_id)=1396986447 AND (SELECT user_version FROM pragma_user_version)=6 AND (SELECT count(*) FROM sqlite_master WHERE name NOT LIKE 'sqlite_%')=15")?;
 guard(&c,"(SELECT generation FROM state)=0 AND NOT EXISTS(SELECT 1 FROM objects) AND NOT EXISTS(SELECT 1 FROM caps)")?;
 let instance=fresh()?;
 c.exec(&format!("CREATE TABLE vn_meta(id INTEGER PRIMARY KEY CHECK(id=1),instance TEXT NOT NULL,incarnation INTEGER NOT NULL CHECK(incarnation>0)); INSERT INTO vn_meta VALUES(1,'{instance}',1);
 CREATE TABLE vn_raw(object INTEGER PRIMARY KEY REFERENCES objects(id));
 CREATE TABLE vn_sessions(id INTEGER PRIMARY KEY AUTOINCREMENT,secret TEXT NOT NULL UNIQUE,revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN(0,1)));
 CREATE TABLE vn_grants(session INTEGER REFERENCES vn_sessions(id),object INTEGER REFERENCES vn_raw(object),cap INTEGER REFERENCES caps(id),PRIMARY KEY(session,object));
 PRAGMA user_version=7; COMMIT;"))?;Ok(String::new())
}
pub fn admit(db:&str,id:i64)->Res<String>{
 let c=tx(db)?;meta(&c)?;
 guard(&c,&format!("EXISTS(SELECT 1 FROM objects WHERE id={id} AND kind='int') AND (SELECT count(*) FROM vn_raw)<256"))?;
 c.exec(&format!("INSERT INTO vn_raw VALUES({id}); COMMIT;"))?;Ok(String::new())
}
pub fn session(db:&str,raw:&[String])->Res<String>{
 if !(1..=LIMIT).contains(&raw.len()){return Err("session bound".into())}
 let secret=fresh()?;let h=token(&secret)?;let c=tx(db)?;meta(&c)?;
 guard(&c,"(SELECT count(*) FROM vn_sessions)<256")?;
 c.exec(&format!("INSERT INTO vn_sessions(secret) VALUES('{h}');"))?;
 for cap in raw{
  let t=token(cap)?;
  guard(&c,&format!("(SELECT count(*) FROM live_caps l JOIN vn_raw a ON a.object=l.object_id WHERE l.token='{t}' AND (l.rights&1)=1)=1"))?;
  c.exec(&format!("INSERT INTO vn_grants SELECT s.id,l.object_id,k.id FROM vn_sessions s,live_caps l JOIN caps k ON k.token=l.token WHERE s.secret='{h}' AND l.token='{t}';"))?;
 }
 c.exec("COMMIT;")?;Ok(format!("{secret}\n"))
}
pub fn revoke_session(db:&str,raw:&str)->Res<String>{
 let h=token(raw)?;let c=tx(db)?;meta(&c)?;
 guard(&c,&format!("EXISTS(SELECT 1 FROM vn_sessions WHERE secret='{h}' AND revoked=0)"))?;
 c.exec(&format!("UPDATE vn_sessions SET revoked=1 WHERE secret='{h}'; COMMIT;"))?;Ok(String::new())
}
// In this fixture all trusted checkout calls must use this path. No legacy
// guest transport is admitted by the vnext broker.
pub fn checkout(db:&str,g:i64,root:i64)->Res<String>{
 let c=tx(db)?;meta(&c)?;
 guard(&c,&format!("(SELECT generation FROM state)={g} AND {g}<9223372036854775807 AND EXISTS(SELECT 1 FROM roots WHERE id={root}) AND (SELECT incarnation FROM vn_meta)<9223372036854775807"))?;
 c.exec(&format!("UPDATE state SET root={root},generation=generation+1; UPDATE vn_meta SET incarnation=incarnation+1; COMMIT;"))?;Ok(String::new())
}
fn grant(c:&sqlite::Connection,s:&str,id:i64,m:i64)->Res<i64>{
 let cap=integer(c,&format!("SELECT k.id FROM vn_sessions s JOIN vn_grants g ON g.session=s.id JOIN caps k ON k.id=g.cap JOIN live_caps l ON l.token=k.token JOIN vn_raw a ON a.object=g.object WHERE s.secret='{s}' AND s.revoked=0 AND g.object={id} AND l.object_id={id} AND (l.rights & {m})={m};"))?;
 c.exec(&flow::public_guard(id))?;Ok(cap)
}
fn row(c:&sqlite::Connection,id:i64)->Res<Read>{
 let s=one(c,&format!("SELECT e.version FROM entries e JOIN objects o ON o.id=e.object_id WHERE e.root=(SELECT root FROM state) AND e.object_id={id} AND o.kind='int';"))?;
 let v=num(&s)?;
 let raw=c.read_blob("SELECT payload FROM versions WHERE id=?1 AND object_id=?2;",&[v,id])?;
 let value=std::str::from_utf8(&raw).map_err(|_|"int")?.parse::<i64>().map_err(|_|"int")?;
 Ok(Read{version:v,value})
}
fn handle(raw:&[u8])->String{raw.iter().map(|b|format!("{b:02x}")).collect()}
fn unhex(s:&str)->Res<Vec<u8>>{(0..s.len()).step_by(2).map(|i|u8::from_str_radix(&s[i..i+2],16).map_err(|_|"hex".into())).collect()}
fn snapshot(db:&str,s:String,ids:Vec<i64>,map:&mut HashMap<String,Snap>)->Res<Vec<u8>>{
 if map.len()>=TOKENS{return Err("quota".into())}
 let c=tx(db)?;let(store,inc)=meta(&c)?;
 let mut reads=BTreeMap::new();
 for id in ids{grant(&c,&s,id,1)?;reads.insert(id,row(&c,id)?);}
 c.exec("COMMIT;")?;drop(c);
 let current=tx(db)?;let(now,epoch)=meta(&current)?;
 if now!=store||epoch!=inc{return Err("changed".into())}
 for &id in reads.keys(){grant(&current,&s,id,1)?;}
 current.exec("COMMIT;")?;
 let raw=fresh()?;let key=token(&raw)?;
 if map.contains_key(&key){return Err("collision".into())}
 let mut out=unhex(&raw)?;out.push(reads.len() as u8);
 for (&id,r) in &reads{out.extend_from_slice(&(id as u64).to_be_bytes());out.extend_from_slice(&r.value.to_be_bytes());}
 map.insert(key,Snap{session:s,store,inc,reads,expiry:Instant::now()+TTL});Ok(out)
}
#[cfg(vnext_fault_fixture)]
fn barrier(phase:&str){
 use std::io::Write;
 if std::env::var("SEDRA_VNEXT_PAUSE").ok().as_deref()==Some(phase){
  println!("{phase}");std::io::stdout().flush().unwrap();let mut line=String::new();let _=std::io::stdin().read_line(&mut line);
 }
}
fn commit(db:&str,s:String,key:String,changes:BTreeMap<i64,i64>,map:&mut HashMap<String,Snap>)->Res<Option<Vec<u8>>>{
 let snap=map.get(&key).ok_or("unconfirmed")?;
 if snap.session!=s||!changes.keys().all(|id|snap.reads.contains_key(id)){return Err("unconfirmed".into())}
 let c=tx(db)?;let(store,inc)=meta(&c)?;
 if store!=snap.store{return Err("unconfirmed".into())}
 let mut caps=BTreeMap::new();
 for &id in snap.reads.keys(){caps.insert(id,grant(&c,&s,id,if changes.contains_key(&id){3}else{1})?);}
 if inc!=snap.inc{return Ok(None)}
 for (&id,r) in &snap.reads{if row(&c,id)?.version!=r.version{return Ok(None)}}
 let changed:Vec<_>=changes.iter().filter(|(id,x)|snap.reads[id].value!=**x).collect();
 if !changed.is_empty(){
  guard(&c,"(SELECT generation FROM state)<9223372036854775807")?;
  c.exec("INSERT INTO roots(parent) SELECT root FROM state; CREATE TEMP TABLE target(root INTEGER); INSERT INTO target VALUES(last_insert_rowid()); INSERT INTO entries SELECT (SELECT root FROM target),object_id,version FROM entries WHERE root=(SELECT root FROM state);")?;
  for (&id,&x) in changed{
   let value=hex(&x.to_string());let cap=caps[&id];
   c.exec(&format!("INSERT INTO versions(object_id,payload) VALUES({id},X'{value}'); INSERT OR REPLACE INTO entries VALUES((SELECT root FROM target),{id},last_insert_rowid()); INSERT INTO authority_events(action,cap_id) VALUES('write',{cap});"))?;
  }
  c.exec("UPDATE state SET root=(SELECT root FROM target),generation=generation+1;")?;
 }
 #[cfg(vnext_fault_fixture)] barrier("BEFORE_COMMIT");
 c.exec("COMMIT;")?;
 #[cfg(vnext_fault_fixture)] barrier("AFTER_COMMIT");
 map.remove(&key);Ok(Some(vec![]))
}
fn parse_id(b:&[u8])->Res<i64>{let id=u64::from_be_bytes(b.try_into().map_err(|_|"id")?);if id==0||id>i64::MAX as u64{return Err("id".into())}Ok(id as i64)}
enum Request{Snapshot(String,Vec<i64>),Commit(String,String,BTreeMap<i64,i64>)}
fn decode(body:&[u8])->Res<Request>{
 if body.len()<38||!body.starts_with(b"VNX1"){return Err("frame".into())}
 let session=token(&handle(&body[5..37]))?;
 match body[4]{
  1=>{let n=body[37] as usize;if !(1..=LIMIT).contains(&n)||body.len()!=38+8*n{return Err("length".into())}
   let mut ids=Vec::new();for b in body[38..].chunks_exact(8){let id=parse_id(b)?;if ids.contains(&id){return Err("duplicate".into())}ids.push(id);}Ok(Request::Snapshot(session,ids))},
  2=>{if body.len()<70{return Err("length".into())}
   let key=token(&handle(&body[37..69]))?;let n=body[69] as usize;
   if !(1..=LIMIT).contains(&n)||body.len()!=70+16*n{return Err("length".into())}
   let mut changes=BTreeMap::new();for b in body[70..].chunks_exact(16){let id=parse_id(&b[..8])?;let x=i64::from_be_bytes(b[8..].try_into().map_err(|_|"int")?);if changes.insert(id,x).is_some(){return Err("duplicate".into())}}
   Ok(Request::Commit(session,key,changes))},
  _=>Err("unsupported".into())
 }
}
pub fn dispatch(db:&str,body:&[u8])->(u8,Vec<u8>){
 let req=match decode(body){Ok(r)=>r,Err(_)=>return (1,vec![])};
 let mut map=match SNAPS.get_or_init(||Mutex::new(HashMap::new())).lock(){Ok(m)=>m,Err(_)=>return (3,vec![])};
 map.retain(|_,s|s.expiry>Instant::now());
 let result=match req{Request::Snapshot(s,ids)=>snapshot(db,s,ids,&mut map).map(Some),Request::Commit(s,key,changes)=>commit(db,s,key,changes,&mut map)};
 match result{Ok(Some(v))=>(0,v),Ok(None)=>(4,vec![]),Err(_)=>(3,vec![])}
}
#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn exact_decoder(){let mut b=b"VNX1\x01".to_vec();b.extend([3;32]);b.push(1);b.extend(1u64.to_be_bytes());assert!(decode(&b).is_ok());for i in 0..b.len(){assert!(decode(&b[..i]).is_err());}b.push(0);assert!(decode(&b).is_err());}
}
