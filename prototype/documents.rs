//! v6 research candidate, Linux only. Namespace-scoped document publication.
//! Only canonical numeric IDs and canonical schema-1 JSON supported.
//! No guest SQL, arbitrary filesystem paths, or implicit creation authority.
use crate::{Res,sqlite,token,sha256,fresh,auth,GUARD,PREFIX,VERSION_GUARD,num};
use std::collections::HashSet;
#[cfg(all(document_recheck_fixture,not(document_snapshot_fixture)))]
compile_error!("document_recheck_fixture requires document_snapshot_fixture");
// Test-only build; normal binary has no pause or environment hook.
#[cfg(document_fault_fixture)]
fn fault_barrier(phase:&str){
 use std::io::Write;
 if std::env::var("SEDRA_TEST_DOC_PAUSE").ok().as_deref()==Some(phase){
  println!("{phase}");std::io::stdout().flush().unwrap();let mut line=String::new();let _=std::io::stdin().read_line(&mut line);
 }
}
#[cfg(document_profile_fixture)]
macro_rules! mark { ($name:literal,$start:ident) => { eprintln!("SR006 {} {}",$name,$start.elapsed().as_nanos()); $start=std::time::Instant::now(); }; }
#[cfg(not(document_profile_fixture))]
macro_rules! mark { ($name:literal,$start:ident) => {}; }
const MAX_PARTS:usize=31;
const MAX_VALUE:usize=65536;
const MAX_FRAME:usize=4_300_000;
fn hex(b:&[u8])->String{
 const DIGITS:&[u8;16]=b"0123456789abcdef";
 let mut out=String::with_capacity(b.len()*2);
 for &x in b{out.push(DIGITS[(x>>4) as usize] as char);out.push(DIGITS[(x&15) as usize] as char);}
 out
}
fn tx(db:&str)->Res<sqlite::Connection>{
 #[cfg(document_profile_fixture)] let mut stamp=std::time::Instant::now();
 let c=sqlite::Connection::open(db,false)?;c.exec(PREFIX)?;mark!("open",stamp);c.exec("BEGIN IMMEDIATE;")?;mark!("begin",stamp);c.exec(VERSION_GUARD)?;c.exec(GUARD)?;mark!("schema",stamp);#[cfg(document_profile_fixture)] let _=stamp;Ok(c)
}
// Research-only: main database opened read-only. TEMP guards remain writable.
// The first main-database read fixes the SQLite snapshot, including authority.
#[cfg(document_snapshot_fixture)]
fn snapshot_tx(db:&str)->Res<sqlite::Connection>{
 let c=sqlite::Connection::open_readonly(db)?;
 c.exec("PRAGMA foreign_keys=ON; BEGIN;")?;
 c.exec(VERSION_GUARD)?;c.exec(GUARD)?;Ok(c)
}
#[cfg(not(document_snapshot_fixture))]
fn snapshot_tx(db:&str)->Res<sqlite::Connection>{tx(db)}
#[cfg(document_snapshot_barrier_fixture)]
fn snapshot_barrier(){
 use std::io::Write;
 if std::env::var("SEDRA_TEST_READ_PAUSE").ok().as_deref()==Some("authorized"){
  println!("READ_AUTHORIZED");std::io::stdout().flush().unwrap();
  let mut line=String::new();let _=std::io::stdin().read_line(&mut line);
 }
}
fn one(c:&sqlite::Connection,sql:&str)->Res<String>{
 let s=c.exec(sql)?;let s=s.strip_suffix('\n').ok_or("missing row")?;if s.contains('\n'){return Err("multiple rows".into())}Ok(s.into())
}
fn integer(c:&sqlite::Connection,sql:&str)->Res<i64>{num(&one(c,sql)?)}
fn guard(c:&sqlite::Connection,predicate:&str)->Res<()>{c.exec(&format!("INSERT INTO guard VALUES(CASE WHEN {predicate} THEN 1 ELSE 0 END);"))?;Ok(())}
fn public_predicate(doc:i64)->String{
 format!("EXISTS(SELECT 1 FROM objects WHERE id={doc} AND kind='manifest') AND NOT EXISTS(SELECT 1 FROM confidential WHERE object_id={doc} OR object_id IN(SELECT segment FROM doc_segments WHERE doc={doc}))")
}
fn public(c:&sqlite::Connection,doc:i64)->Res<()>{guard(c,&public_predicate(doc))}
// One new main-database snapshot, no reopen or temp table construction.
// Same predicates, exactly one live grant, common failure on any SQL error.
#[cfg(document_recheck_fixture)]
fn recheck(c:&sqlite::Connection,t:&str,doc:i64,rights:i64)->Res<()>{
 let sql=format!("SELECT CASE WHEN ({}) AND ({})=1 AND ({}) THEN 1 ELSE 0 END;",crate::VERSION_PREDICATE,crate::auth_count(t,doc,rights),public_predicate(doc));
 if one(c,&sql)?!="1"{return Err("unconfirmed".into())}
 Ok(())
}
fn create_right(c:&sqlite::Connection,t:&str,doc:i64)->Res<()>{
 c.exec(&auth(t,doc,3))?;public(c,doc)?;
 guard(c,&format!("EXISTS(SELECT 1 FROM caps c JOIN doc_create d ON d.cap_id=c.id WHERE c.token='{t}' AND c.object_id={doc})"))
}
pub fn namespace(db:&str,doc:i64)->Res<String>{
 if doc==0{return Err("invalid namespace".into())}
 let c=tx(db)?;guard(&c,"(SELECT count(*) FROM objects WHERE kind='manifest')<256")?;
 c.exec(&format!("INSERT INTO objects VALUES({doc},'manifest'); COMMIT;"))?;Ok(String::new())
}
pub fn issue(db:&str,doc:i64,m:i64)->Res<String>{
 if m&3!=3{return Err("create requires read/write".into())}
 let raw=fresh()?;let t=token(&raw)?;let c=tx(db)?;
 guard(&c,&format!("EXISTS(SELECT 1 FROM objects WHERE id={doc} AND kind='manifest') AND (SELECT count(*) FROM caps)<4096"))?;
 c.exec(&format!("INSERT INTO caps(token,object_id,rights) VALUES('{t}',{doc},{m}); INSERT INTO doc_create VALUES(last_insert_rowid()); COMMIT;"))?;
 Ok(format!("{raw}\n"))
}
struct Cursor<'a>{b:&'a[u8],i:usize}
impl<'a> Cursor<'a>{
 fn take(&mut self,n:usize)->Res<&'a[u8]>{let end=self.i.checked_add(n).ok_or("overflow")?;let s=self.b.get(self.i..end).ok_or("truncated")?;self.i=end;Ok(s)}
 fn u8(&mut self)->Res<u8>{Ok(self.take(1)?[0])}
 fn n(&mut self)->Res<i64>{let n=u64::from_be_bytes(self.take(8)?.try_into().map_err(|_|"number")?);i64::try_from(n).map_err(|_|"number".into())}
 fn id(&mut self)->Res<i64>{let n=self.n()?;if n==0{Err("zero id".into())}else{Ok(n)}}
 fn handle(&mut self)->Res<String>{Ok(hex(self.take(32)?))}
 fn value(&mut self)->Res<&'a[u8]>{let n=u32::from_be_bytes(self.take(4)?.try_into().map_err(|_|"length")?) as usize;if n>MAX_VALUE{return Err("oversize".into())}self.take(n)}
 fn done(&self)->Res<()>{if self.i==self.b.len(){Ok(())}else{Err("trailing".into())}}
}
struct Part{id:i64,bytes:Vec<u8>}
struct Publish{doc:i64,cap:String,request:String,g:i64,v:i64,parts:Vec<Part>,manifest:Vec<u8>,digest:String}
fn canonical(doc:i64,parts:&[Part])->Res<Vec<u8>>{
 if parts.len()>MAX_PARTS{return Err("too many parts".into())}
 let mut seen=HashSet::from([doc]);let mut data=Vec::new();let mut desc=Vec::new();
 for p in parts{
  if p.id<=0||!seen.insert(p.id)||p.bytes.is_empty()||p.bytes.len()>MAX_VALUE||std::str::from_utf8(&p.bytes).is_err(){return Err("invalid part".into())}
  desc.push(format!(r#"{{"id":"{}","bytes":{},"sha256":"{}"}}"#,p.id,p.bytes.len(),sha256(&p.bytes)?));data.extend_from_slice(&p.bytes);
 }
 Ok(format!(r#"{{"schema":1,"bytes":{},"sha256":"{}","segments":[{}]}}"#,data.len(),sha256(&data)?,desc.join(",")).into_bytes())
}
enum Req{Snapshot(i64,String,Option<i64>),Publish(Publish),Receipt(i64,String,String)}
fn decode(body:&[u8])->Res<Req>{
 if body.len()>MAX_FRAME||!body.starts_with(b"SDR1"){return Err("invalid frame".into())}
 let mut c=Cursor{b:body,i:4};let op=c.u8()?;let doc=c.id()?;let cap=c.handle()?;
 let r=match op{
 5|8=>{let root=if op==8{Some(c.id()?)}else{None};Req::Snapshot(doc,cap,root)},
 6=>{
  let request=c.handle()?;let g=c.n()?;let v=c.n()?;let n=c.u8()? as usize;
  if n>MAX_PARTS||g==i64::MAX||v==i64::MAX{return Err("bounds".into())}
  let mut parts=Vec::new();for _ in 0..n{parts.push(Part{id:c.id()?,bytes:c.value()?.to_vec()});}
  let manifest=c.value()?.to_vec();if canonical(doc,&parts)?!=manifest{return Err("invalid canonical manifest".into())}
  Req::Publish(Publish{doc,cap,request,g,v,parts,manifest,digest:sha256(body)?})
 },
 7=>Req::Receipt(doc,cap,c.handle()?),
 _=>return Err("unsupported".into())
 };c.done()?;Ok(r)
}
fn version(c:&sqlite::Connection,doc:i64,root:i64)->Res<i64>{
 integer(c,&format!("SELECT coalesce((SELECT version FROM entries WHERE root={root} AND object_id={doc}),0);"))
}
fn append_value(out:&mut Vec<u8>,v:&[u8])->Res<()>{if v.len()>MAX_VALUE{return Err("value limit".into())}out.extend_from_slice(&(v.len() as u32).to_be_bytes());out.extend_from_slice(v);Ok(())}
fn committed(g:i64,v:i64)->Vec<u8>{let mut a=vec![5];a.extend_from_slice(&(g as u64).to_be_bytes());a.extend_from_slice(&(v as u64).to_be_bytes());a}
fn snapshot(db:&str,doc:i64,cap:&str,root:Option<i64>)->Res<Vec<u8>>{
 #[cfg(document_profile_fixture)] let mut stamp=std::time::Instant::now();
 let historical=root.is_some();let t=token(cap)?;let c=snapshot_tx(db)?;c.exec(&auth(&t,doc,if historical{5}else{1}))?;public(&c,doc)?;mark!("snapshot_setup_auth",stamp);
 #[cfg(document_snapshot_barrier_fixture)] snapshot_barrier();
 let generation=integer(&c,"SELECT generation FROM state;")?;
 let root=match root{Some(r)=>r,None=>integer(&c,"SELECT root FROM state;")?};
 let v=version(&c,doc,root)?;if v==0{return Err("missing manifest".into())}
 let manifest=c.read_blob("SELECT payload FROM versions WHERE id=?1 AND object_id=?2;",&[v,doc])?;
 let ids=c.exec(&format!("SELECT segment FROM doc_parts WHERE manifest_version={v} ORDER BY ordinal;"))?;
 let mut parts=Vec::new();
 for line in ids.lines(){
  let id=num(line)?;if parts.len()>=MAX_PARTS{return Err("part limit".into())}
  let bytes=c.read_blob("SELECT v.payload FROM entries e JOIN versions v ON v.id=e.version AND v.object_id=e.object_id JOIN doc_segments d ON d.segment=e.object_id JOIN objects o ON o.id=e.object_id WHERE e.root=?1 AND e.object_id=?2 AND d.doc=?3 AND o.kind='segment';",&[root,id,doc])?;
  parts.push(Part{id,bytes});
 }
 mark!("snapshot_sql_decode",stamp);if canonical(doc,&parts)?!=manifest{return Err("integrity".into())}
 let mut out=vec![4];out.extend_from_slice(&(generation as u64).to_be_bytes());out.extend_from_slice(&(v as u64).to_be_bytes());append_value(&mut out,&manifest)?;out.push(parts.len() as u8);
 for p in parts{out.extend_from_slice(&(p.id as u64).to_be_bytes());append_value(&mut out,&p.bytes)?}
 mark!("snapshot_verify_encode",stamp);c.exec("COMMIT;")?;mark!("snapshot_commit",stamp);
 // Fresh authority snapshot after the data snapshot is closed. Never serve a
 // buffered result if revocation/classification was already visible here.
 #[cfg(all(document_snapshot_fixture,not(document_recheck_fixture)))]
 {
  drop(c);
  let current=snapshot_tx(db)?;
  current.exec(&auth(&t,doc,if historical{5}else{1}))?;public(&current,doc)?;
  current.exec("COMMIT;")?;mark!("snapshot_recheck",stamp);
 }
 #[cfg(document_recheck_fixture)]
 {recheck(&c,&t,doc,if historical{5}else{1})?;mark!("snapshot_recheck",stamp);}
 #[cfg(document_profile_fixture)] let _=stamp;Ok(out)
}
fn lookup(c:&sqlite::Connection,doc:i64,t:&str,req:&str)->Res<Option<(String,i64,i64)>>{
 let row=c.exec(&format!("SELECT r.digest,r.generation,r.manifest_version FROM doc_receipts r JOIN caps c ON c.id=r.cap_id WHERE r.request_id='{req}' AND r.doc={doc} AND c.token='{t}';"))?;
 if row.is_empty(){return Ok(None)}
 let mut a=row.trim_end().split('|');let d=a.next().ok_or("receipt")?.to_owned();let g=num(a.next().ok_or("receipt")?)?;let v=num(a.next().ok_or("receipt")?)?;if a.next().is_some(){return Err("receipt".into())}Ok(Some((d,g,v)))
}
fn receipt(db:&str,doc:i64,cap:&str,req:&str)->Res<Vec<u8>>{
 #[cfg(document_profile_fixture)] let mut stamp=std::time::Instant::now();
 let t=token(cap)?;let c=tx(db)?;create_right(&c,&t,doc)?;
 mark!("receipt_setup_auth",stamp);let (_,g,v)=lookup(&c,doc,&t,req)?.ok_or("unconfirmed")?;mark!("receipt_lookup",stamp);c.exec("COMMIT;")?;mark!("receipt_commit",stamp);#[cfg(document_profile_fixture)] let _=stamp;Ok(committed(g,v))
}
// Conflict is returned only after current authorization. Every other storage
// failure, missing/foreign receipt, or denial is a common non-confirmation.
fn publish(db:&str,p:Publish)->Res<Option<Vec<u8>>>{
 #[cfg(document_profile_fixture)] let mut stamp=std::time::Instant::now();
 let t=token(&p.cap)?;let c=tx(db)?;create_right(&c,&t,p.doc)?;mark!("publish_setup_auth",stamp);
 if let Some((d,g,v))=lookup(&c,p.doc,&t,&p.request)?{if d!=p.digest{return Err("unconfirmed".into())}c.exec("COMMIT;")?;return Ok(Some(committed(g,v)))}
 guard(&c,&format!("NOT EXISTS(SELECT 1 FROM doc_receipts WHERE request_id='{}')",p.request))?;
 let g=integer(&c,"SELECT generation FROM state;")?;let root=integer(&c,"SELECT root FROM state;")?;
 if g!=p.g||version(&c,p.doc,root)?!=p.v{return Ok(None)}
 guard(&c,&format!("(SELECT count(*) FROM doc_receipts)<4096 AND (SELECT count(*) FROM doc_segments)+{}<=8192",p.parts.len()))?;
 for part in &p.parts{guard(&c,&format!("NOT EXISTS(SELECT 1 FROM objects WHERE id={})",part.id))?;}
 mark!("publish_cas_limits",stamp);c.exec("INSERT INTO roots(parent) SELECT root FROM state; CREATE TEMP TABLE target(root INTEGER); INSERT INTO target VALUES(last_insert_rowid()); INSERT INTO entries SELECT (SELECT root FROM target),object_id,version FROM entries WHERE root=(SELECT root FROM state);")?;
 mark!("publish_root_copy",stamp);for part in &p.parts{
  let id=part.id;let doc=p.doc;
  c.exec(&format!("INSERT INTO objects VALUES({id},'segment'); INSERT INTO doc_segments VALUES({id},{doc});"))?;
  c.insert_version_blob(id,&part.bytes)?;
  c.exec(&format!("INSERT INTO entries VALUES((SELECT root FROM target),{id},last_insert_rowid());"))?;
 }
 c.insert_version_blob(p.doc,&p.manifest)?;
 c.exec(&format!("CREATE TEMP TABLE mv(v INTEGER); INSERT INTO mv VALUES(last_insert_rowid()); INSERT OR REPLACE INTO entries VALUES((SELECT root FROM target),{},(SELECT v FROM mv));",p.doc))?;
 let v=integer(&c,"SELECT v FROM mv;")?;
 for (i,part) in p.parts.iter().enumerate(){c.exec(&format!("INSERT INTO doc_parts VALUES({v},{i},{});",part.id))?;}
 c.exec(&format!("UPDATE state SET root=(SELECT root FROM target),generation=generation+1; INSERT INTO authority_events(action,cap_id) SELECT 'write',id FROM caps WHERE token='{t}'; INSERT INTO doc_receipts SELECT '{}','{}',id,{},generation,{v} FROM caps,state WHERE token='{t}';",p.request,p.digest,p.doc))?;
 mark!("publish_insert",stamp);
 #[cfg(document_fault_fixture)]
 fault_barrier("BEFORE_COMMIT");
 c.exec("COMMIT;")?;mark!("publish_commit",stamp);#[cfg(document_profile_fixture)] let _=stamp;
 #[cfg(document_fault_fixture)]
 fault_barrier("AFTER_COMMIT");
 Ok(Some(committed(g+1,v)))
}
pub fn dispatch(db:&str,body:&[u8])->(u8,Vec<u8>){
 #[cfg(document_profile_fixture)] let mut stamp=std::time::Instant::now();
 let decoded=decode(body);mark!("decode",stamp);#[cfg(document_profile_fixture)] let _=stamp;
 match decoded{
  Err(_)=>(1,vec![]),
  Ok(r)=>{let x=match r{Req::Snapshot(d,c,r)=>snapshot(db,d,&c,r).map(Some),Req::Publish(p)=>publish(db,p),Req::Receipt(d,c,q)=>receipt(db,d,&c,&q).map(Some)};
   match x{Ok(Some(v))=>(0,v),Ok(None)=>(4,vec![]),Err(_)=>(3,vec![])}
  }
 }
}
#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn hex_all_bytes(){let b:Vec<u8>=(0..=255).collect();let expected:String=b.iter().map(|x|format!("{x:02x}")).collect();assert_eq!(hex(&b),expected);}
 #[test]fn bounded_decode(){
  let mut a=b"SDR1\x05".to_vec();a.extend(1u64.to_be_bytes());a.extend([0;32]);
  assert!(decode(&a).is_ok());for i in 0..a.len(){assert!(decode(&a[..i]).is_err());}a.push(0);assert!(decode(&a).is_err());
  let mut seed=17u32;for n in 0..10000{let mut b=b"SDR1\x06".to_vec();for _ in 0..n%160{seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;b.push(seed as u8);}let _=decode(&b);}
 }
}
