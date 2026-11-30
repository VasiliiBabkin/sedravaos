//! Independent LDOC storage semantic candidate (not v5, not a guest ABI).
//! Only public synthetic documents; trusted in-process test operator.
//! Existing minimal SQLite FFI copied unchanged during build.
mod sqlite;
use sqlite::Connection;
use sedrava_core::{document::Document,document_store::{self as ds,DocumentStore,Prepared,Snapshot,ObjectValue,Manifest,CommitOutcome as O},Error,Result,Value};
use sha2::{Sha256,Digest};
use std::{path::Path,fs::OpenOptions,os::unix::fs::OpenOptionsExt,io::Write};
type R<T>=std::result::Result<T,String>;
const SCHEMA:&str=r#"
BEGIN IMMEDIATE;
PRAGMA application_id=1396986448;
PRAGMA user_version=1;
CREATE TABLE generation(g INTEGER NOT NULL CHECK(g>=0));
INSERT INTO generation VALUES(0);
CREATE TABLE docs(id TEXT PRIMARY KEY, version INTEGER NOT NULL DEFAULT 0 CHECK(version>=0));
CREATE TABLE caps(token TEXT PRIMARY KEY,doc TEXT NOT NULL REFERENCES docs(id),rights INTEGER NOT NULL CHECK(rights BETWEEN 1 AND 15),revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN(0,1)));
CREATE TABLE ids(id TEXT PRIMARY KEY,doc TEXT NOT NULL REFERENCES docs(id),kind TEXT NOT NULL CHECK(kind IN('manifest','segment')));
CREATE TABLE manifests(doc TEXT REFERENCES docs(id),version INTEGER NOT NULL CHECK(version>0),body BLOB NOT NULL CHECK(length(body)<=65536),PRIMARY KEY(doc,version));
CREATE TABLE segments(id TEXT PRIMARY KEY REFERENCES ids(id),doc TEXT NOT NULL REFERENCES docs(id),body BLOB NOT NULL CHECK(length(body)>0 AND length(body)<=65536));
CREATE TABLE receipts(request TEXT PRIMARY KEY,token TEXT NOT NULL REFERENCES caps(token),doc TEXT NOT NULL REFERENCES docs(id),fingerprint TEXT NOT NULL,g INTEGER NOT NULL,version INTEGER NOT NULL);
CREATE TRIGGER segment_immutable_update BEFORE UPDATE ON segments BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER segment_immutable_delete BEFORE DELETE ON segments BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER id_immutable_update BEFORE UPDATE ON ids BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER id_immutable_delete BEFORE DELETE ON ids BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER manifest_immutable_update BEFORE UPDATE ON manifests BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER manifest_immutable_delete BEFORE DELETE ON manifests BEGIN SELECT RAISE(ABORT,'immutable'); END;
COMMIT;
"#;
fn hex(b:&[u8])->String{b.iter().map(|x|format!("{x:02x}")).collect()}
fn unhex(s:&str)->R<Vec<u8>>{if s.len()%2!=0||!s.bytes().all(|b|b.is_ascii_hexdigit()){return Err("invalid hex".into())}(0..s.len()).step_by(2).map(|i|u8::from_str_radix(&s[i..i+2],16).map_err(|_|"invalid hex".into())).collect()}
fn sha(b:&[u8])->String{format!("{:x}",Sha256::digest(b))}
fn ident(s:&str)->R<&str>{if !s.is_empty()&&s.len()<=128&&s.bytes().all(|b|b.is_ascii_alphanumeric()||matches!(b,b'-'|b'_'|b'.')){Ok(s)}else{Err("invalid identifier".into())}}
fn one(c:&Connection,sql:&str)->R<String>{let s=c.exec(sql)?;let s=s.strip_suffix('\n').ok_or("missing row")?;if s.contains('\n'){return Err("multiple rows".into())}Ok(s.into())}
fn number(s:&str)->R<u64>{s.parse().map_err(|_|"invalid number".into())}
fn scalar(c:&Connection,sql:&str)->R<u64>{number(&one(c,sql)?)}
struct Tx<'a>{c:&'a Connection,done:bool}
impl<'a> Tx<'a>{fn new(c:&'a Connection)->R<Self>{c.exec("BEGIN IMMEDIATE;")?;Ok(Self{c,done:false})}fn finish(mut self)->R<()>{self.c.exec("COMMIT;")?;self.done=true;Ok(())}}
impl Drop for Tx<'_>{fn drop(&mut self){if !self.done{let _=self.c.exec("ROLLBACK;");}}}
struct Cap([u8;32]);
impl Cap{fn digest(&self)->String{sha(&self.0)}}
struct Store{c:Connection,pause:u8}
impl Store{
 fn open(path:&Path,create:bool)->R<Self>{
  if create{OpenOptions::new().create_new(true).write(true).mode(0o600).open(path).map_err(|e|e.to_string())?;}
  let c=Connection::open(path.to_str().ok_or("path")?,create)?;
  if !create && (scalar(&c,"PRAGMA application_id;")?!=1396986448||scalar(&c,"PRAGMA user_version;")?!=1){return Err("wrong schema".into())}
  if one(&c,"PRAGMA journal_mode=DELETE;")?!="delete"{return Err("journal profile".into())}
  c.exec("PRAGMA synchronous=EXTRA; PRAGMA foreign_keys=ON;")?;
  if scalar(&c,"PRAGMA synchronous;")?!=3||scalar(&c,"PRAGMA foreign_keys;")?!=1{return Err("profile".into())}
  if create{c.exec(SCHEMA)?;}
  Ok(Self{c,pause:0})
 }
 // Trusted setup only; no capability issuance through DocumentStore.
 fn namespace(&self,id:&str)->R<()>{let id=ident(id)?;let tx=Tx::new(&self.c)?;self.c.exec(&format!("INSERT INTO docs(id) SELECT '{id}' WHERE NOT EXISTS(SELECT 1 FROM ids WHERE id='{id}');"))?;if scalar(&self.c,"SELECT changes();")?!=1{return Err("collision".into())}tx.finish()}
 fn issue(&self,doc:&str,rights:u8)->R<Cap>{let doc=ident(doc)?;let mut key=[0;32];getrandom::fill(&mut key).map_err(|_|"random failure")?;let cap=Cap(key);self.c.exec(&format!("INSERT INTO caps(token,doc,rights) VALUES('{}','{doc}',{rights});",cap.digest()))?;Ok(cap)}
 fn revoke(&self,cap:&Cap)->R<()>{self.c.exec(&format!("UPDATE caps SET revoked=1 WHERE token='{}';",cap.digest()))?;Ok(())}
 fn auth(&self,cap:&Cap,doc:&str,rights:u8)->R<bool>{let doc=ident(doc)?;Ok(scalar(&self.c,&format!("SELECT count(*) FROM caps WHERE token='{}' AND doc='{doc}' AND revoked=0 AND (rights & {rights})={rights};",cap.digest()))?==1)}
 fn gen(&self)->R<u64>{scalar(&self.c,"SELECT g FROM generation;")}
 fn current(&self,doc:&str)->R<u64>{let doc=ident(doc)?;scalar(&self.c,&format!("SELECT version FROM docs WHERE id='{doc}';"))}
 fn get_snapshot(&self,cap:&Cap,doc:&str,history:Option<u64>)->R<Snapshot>{
  let doc=ident(doc)?;let tx=Tx::new(&self.c)?;
  if !self.auth(cap,doc,if history.is_some(){5}else{1})?{return Err("denied".into())}
  let generation=self.gen()?;let version=match history{Some(v)=>v,None=>self.current(doc)?};
  if version==0||version>i64::MAX as u64{return Err("missing revision".into())}
  let raw=unhex(&one(&self.c,&format!("SELECT hex(body) FROM manifests WHERE doc='{doc}' AND version={version};"))?)?;
  let m:Manifest=serde_json::from_slice(&raw).map_err(|_|"manifest codec")?;
  if m.segments.len()>31{return Err("segment limit".into())}
  let mut segments=Vec::new();
  for part in m.segments{let id=ident(&part.id)?;let raw=unhex(&one(&self.c,&format!("SELECT hex(s.body) FROM segments s JOIN ids i ON i.id=s.id WHERE s.id='{id}' AND s.doc='{doc}' AND i.doc='{doc}' AND i.kind='segment';"))?)?;
   segments.push(ObjectValue{id:id.into(),version:1,bytes:raw});
  }
  let s=Snapshot{generation,manifest:ObjectValue{id:doc.into(),version,bytes:raw},segments};
  ds::restore(&s).map_err(|e|e.to_string())?;tx.finish()?;Ok(s)
 }
 fn fingerprint(p:&Prepared)->String{
  fn put(h:&mut Sha256,b:&[u8]){h.update((b.len() as u64).to_be_bytes());h.update(b);}
  let mut h=Sha256::new();h.update(b"sedra-ldoc-v1\0");put(&mut h,p.request_id.as_bytes());put(&mut h,p.manifest_id.as_bytes());h.update(p.expected_generation.to_be_bytes());h.update((p.writes.len() as u64).to_be_bytes());
  for w in &p.writes{put(&mut h,w.id.as_bytes());match w.expected_version{None=>h.update([0]),Some(v)=>{h.update([1]);h.update(v.to_be_bytes())}}put(&mut h,&w.bytes);}
  format!("{:x}",h.finalize())
 }
 fn lookup(&self,request:&str)->R<Option<(String,String,String,u64,u64)>>{
  let id=ident(request)?;let s=self.c.exec(&format!("SELECT token,doc,fingerprint,g,version FROM receipts WHERE request='{id}';"))?;
  if s.is_empty(){return Ok(None)}
  let fields:Vec<_>=s.trim_end().split('|').collect();if fields.len()!=5{return Err("receipt".into())}
  Ok(Some((fields[0].into(),fields[1].into(),fields[2].into(),number(fields[3])?,number(fields[4])?)))
 }
 fn do_commit(&self,cap:&Cap,p:&Prepared)->R<O>{
  if p.validate().is_err()||p.expected_generation>=i64::MAX as u64||p.writes.iter().any(|w|ident(&w.id).is_err()||w.expected_version.is_some_and(|v|v>=i64::MAX as u64)){return Ok(O::Rejected)}
  let doc=ident(&p.manifest_id)?;let req=ident(&p.request_id)?;let fingerprint=Self::fingerprint(p);let token=cap.digest();
  let tx=Tx::new(&self.c)?;
  // READ + WRITE + CREATE scope, includes all fresh segment creation.
  if !self.auth(cap,doc,11)?{return Ok(O::Denied)}
  if let Some((old_token,old_doc,old_f,g,v))=self.lookup(req)?{
   if old_token!=token||old_doc!=doc{return Ok(O::Denied)}
   return Ok(if old_f==fingerprint{O::Committed{generation:g,manifest_version:v}}else{O::Rejected});
  }
  let g=self.gen()?;let v=self.current(doc)?;
  let last=p.writes.last().ok_or("empty")?;
  if g!=p.expected_generation||last.expected_version!=if v==0{None}else{Some(v)}{return Ok(O::Conflict)}
  if g>=i64::MAX as u64||v>=i64::MAX as u64||scalar(&self.c,"SELECT count(*) FROM receipts;")?>=4096||scalar(&self.c,"SELECT count(*) FROM ids;")?+p.writes.len() as u64>8192{return Ok(O::Rejected)}
  for w in &p.writes[..p.writes.len()-1]{
   let id=ident(&w.id)?;
   if scalar(&self.c,&format!("SELECT (EXISTS(SELECT 1 FROM ids WHERE id='{id}')) OR (EXISTS(SELECT 1 FROM docs WHERE id='{id}'));"))?!=0{return Ok(O::Conflict)}
  }
  // SQL built only from validated ASCII identifiers, fixed numeric values and hex bytes.
  // All changes including receipt occur in ONE SQLite transaction.
  if v==0{self.c.exec(&format!("INSERT INTO ids VALUES('{doc}','{doc}','manifest');"))?;}
  for w in &p.writes[..p.writes.len()-1]{
   self.c.exec(&format!("INSERT INTO ids VALUES('{}','{doc}','segment');INSERT INTO segments VALUES('{}','{doc}',X'{}');",w.id,w.id,hex(&w.bytes)))?;
  }
  let next=v+1;let ng=g+1;
  self.c.exec(&format!("INSERT INTO manifests VALUES('{doc}',{next},X'{}');UPDATE docs SET version={next} WHERE id='{doc}';UPDATE generation SET g={ng};INSERT INTO receipts VALUES('{req}','{token}','{doc}','{fingerprint}',{ng},{next});",hex(&last.bytes)))?;
  if self.pause==1{pause("BEFORE_COMMIT");}
  tx.finish()?;
  if self.pause==2{pause("AFTER_COMMIT");}
  Ok(O::Committed{generation:ng,manifest_version:next})
 }
 fn counts(&self)->R<(u64,u64,u64)>{Ok((scalar(&self.c,"SELECT count(*) FROM segments;")?,scalar(&self.c,"SELECT count(*) FROM manifests;")?,scalar(&self.c,"SELECT count(*) FROM receipts;")?))}
}
impl DocumentStore for Store{
 type Capability=Cap;
 fn snapshot(&mut self,cap:&Cap,doc:&str)->Result<Snapshot>{self.get_snapshot(cap,doc,None).map_err(Error)}
 fn commit(&mut self,cap:&Cap,p:&Prepared)->O{self.do_commit(cap,p).unwrap_or(O::Unknown)}
 fn receipt(&mut self,cap:&Cap,id:&str)->O{
  let run=||->R<O>{let _tx=Tx::new(&self.c)?;
   match self.lookup(id)?{None=>Ok(O::Unknown),Some((token,doc,_,g,v))=>if token==cap.digest()&&self.auth(cap,&doc,11)?{Ok(O::Committed{generation:g,manifest_version:v})}else{Ok(O::Denied)}}
  };run().unwrap_or(O::Unknown)
 }
}
fn pause(marker:&str){println!("{marker}");std::io::stdout().flush().unwrap();let mut b=String::new();let _=std::io::stdin().read_line(&mut b);}
fn prep(d:&Document,doc:&str,v:Option<u64>,g:u64,req:&str)->Prepared{
 let ids=(0..ds::segment_count(d).unwrap()).map(|i|format!("{req}-s{i}")).collect::<Vec<_>>();
 ds::prepare(d,doc,v,g,req,&ids).unwrap()
}
fn committed(g:u64,v:u64)->O{O::Committed{generation:g,manifest_version:v}}
fn read(s:&mut Store,c:&Cap,doc:&str)->Document{ds::restore(&s.snapshot(c,doc).unwrap()).unwrap()}
fn test_scenario(path:&Path){
 let mut s=Store::open(path,true).unwrap();s.namespace("book").unwrap();s.namespace("other").unwrap();
 let cap=s.issue("book",15).unwrap();let other=s.issue("other",15).unwrap();let ro=s.issue("book",1).unwrap();let no_create=s.issue("book",3).unwrap();
 let unit="Русский English 漢字 العربية 👩‍👩‍👦 е\u{301}\r\n\n";
 let input=Document::new(&(unit.repeat(1024*1024/unit.len()+1)+"MARKER\n")).unwrap();
 let prog=sedrava_core::parse(include_str!("ldoc_writer.sdr")).unwrap();
 let mut state=prog.states.clone();state.insert("body".into(),Value::Document(input.clone()));
 for action in ["add_heading","replace_marker"]{let(next,ok)=sedrava_core::transition(&prog,&state,action).unwrap();assert!(ok);state=next;}
 let Value::Document(doc)=state.get("body").unwrap()else{panic!("type")};
 assert!(doc.bytes()>1024*1024);let p=prep(doc,"book",None,0,"r1");
 assert_eq!(s.commit(&ro,&p),O::Denied);assert_eq!(s.commit(&no_create,&p),O::Denied);assert_eq!(s.commit(&other,&p),O::Denied);assert_eq!(s.counts().unwrap(),(0,0,0));
 println!("PASS explicit create scope and cross-namespace denial");
 assert_eq!(s.commit(&cap,&p),committed(1,1));assert_eq!(read(&mut s,&cap,"book"),*doc);
 assert_eq!(s.commit(&cap,&p),committed(1,1));assert_eq!(s.receipt(&cap,"r1"),committed(1,1));
 assert_eq!(s.gen().unwrap(),1);println!("PASS native runtime -> real codec -> SQLite atomic create -> restore {} bytes, {} segments SHA256 {}",doc.bytes(),p.writes.len()-1,sha(doc.as_str().as_bytes()));
 drop(s);let mut s=Store::open(path,false).unwrap();assert_eq!(read(&mut s,&cap,"book"),*doc);assert_eq!(s.receipt(&cap,"r1"),committed(1,1));println!("PASS reopen with persistent receipt");
 let edited=Document::new(&format!("{}!",doc.as_str())).unwrap();let p2=prep(&edited,"book",Some(1),1,"r2");
 let stale=prep(&edited,"book",Some(1),0,"stale");assert_eq!(s.commit(&cap,&stale),O::Conflict);
 let wrong=prep(&edited,"book",Some(2),1,"wrong");assert_eq!(s.commit(&cap,&wrong),O::Conflict);
 let mut tamper=p2.clone();tamper.writes[0].bytes[0]^=1;assert_eq!(s.commit(&cap,&tamper),O::Rejected);
 let mut dup=p2.clone();dup.writes[0].id=dup.writes[1].id.clone();assert_eq!(s.commit(&cap,&dup),O::Rejected);
 let mut reused=prep(&edited,"book",Some(1),1,"r1");assert_eq!(s.commit(&cap,&reused),O::Rejected);
 reused.request_id="r-new".into();assert_eq!(s.commit(&cap,&reused),O::Conflict);
 assert_eq!(s.gen().unwrap(),1);assert_eq!(s.counts().unwrap(),((p.writes.len()-1) as u64,1,1));println!("PASS stale CAS, wrong version, corrupted batch, duplicate IDs, request collision and reused segments");
 assert_eq!(s.commit(&cap,&p2),committed(2,2));assert_eq!(read(&mut s,&cap,"book"),edited);assert_eq!(ds::restore(&s.get_snapshot(&cap,"book",Some(1)).unwrap()).unwrap(),*doc);assert!(s.get_snapshot(&ro,"book",Some(1)).is_err());
 let seg=&p.writes[0].id;assert!(s.c.exec(&format!("UPDATE segments SET body=X'41' WHERE id='{seg}';")).is_err());
 assert!(s.c.exec(&format!("DELETE FROM segments WHERE id='{seg}';")).is_err());println!("PASS immutable segments, authorized history and no historical grant for readonly cap");
 let maximum=Document::new(&"a".repeat(31*65536)).unwrap();let p3=prep(&maximum,"book",Some(2),2,"r3");assert_eq!(p3.writes.len(),32);
 assert_eq!(s.commit(&cap,&p3),committed(3,3));assert_eq!(read(&mut s,&cap,"book"),maximum);assert!(ds::segment_count(&Document::new(&"a".repeat(31*65536+1)).unwrap()).is_err());
 assert_eq!(s.receipt(&other,"r3"),O::Denied);assert_eq!(s.receipt(&cap,"absent"),O::Unknown);println!("PASS 32 objects, 2031616 bytes, refusal beyond budget, scoped receipt and unknown");
 s.revoke(&cap).unwrap();assert_eq!(s.commit(&cap,&p3),O::Denied);assert_eq!(s.receipt(&cap,"r3"),O::Denied);assert!(s.snapshot(&cap,"book").is_err());assert!(s.get_snapshot(&cap,"book",Some(1)).is_err());let newcap=s.issue("book",15).unwrap();assert_eq!(s.receipt(&newcap,"r3"),O::Denied);assert_eq!(read(&mut s,&newcap,"book"),maximum);assert_eq!(s.gen().unwrap(),3);
 assert_eq!(one(&s.c,"PRAGMA integrity_check;").unwrap(),"ok");assert_eq!(s.c.exec("PRAGMA foreign_key_check;").unwrap(),"");println!("PASS revocation applies to current/history/receipt/replay, new independent capability and integrity");
}
fn main(){
 let a:Vec<_>=std::env::args().collect();assert_eq!(a.len(),3);let path=Path::new(&a[2]);match a[1].as_str(){
 "scenario"=>test_scenario(path),
 "fault-init"=>{let s=Store::open(path,true).unwrap();s.namespace("book").unwrap();let cap=s.issue("book",15).unwrap();println!("{}",hex(&cap.0));},
 "race-a"|"race-b"|"race-check"=>{
  let mut key=String::new();std::io::stdin().read_line(&mut key).unwrap();let cap=Cap(unhex(key.trim()).unwrap().try_into().unwrap());
  let mut s=Store::open(path,false).unwrap();
  if a[1]=="race-check"{
   let ra=s.receipt(&cap,"race-a");let rb=s.receipt(&cap,"race-b");
   let expected=match (ra,rb){(O::Committed{generation:1,manifest_version:1},O::Unknown)=>"A",(O::Unknown,O::Committed{generation:1,manifest_version:1})=>"B",_=>panic!("invalid receipts")};
   assert_eq!(s.gen().unwrap(),1);assert_eq!(s.counts().unwrap(),(16,1,1));assert_eq!(read(&mut s,&cap,"book").as_str(),expected.repeat(1048576));
   assert_eq!(one(&s.c,"PRAGMA integrity_check;").unwrap(),"ok");println!("PASS two competing processes: one complete publication, one conflict, one receipt");
  }else{
   let letter=if a[1]=="race-a"{"A"}else{"B"};let d=Document::new(&letter.repeat(1048576)).unwrap();let p=prep(&d,"book",None,0,&a[1]);
   match s.commit(&cap,&p){O::Committed{generation:1,manifest_version:1}=>println!("COMMITTED"),O::Conflict=>println!("CONFLICT"),o=>panic!("unexpected {o:?}")}
  }
 },
 "fault-before"|"fault-after"|"fault-check-before"|"fault-check-after"=>{
  let mut key=String::new();std::io::stdin().read_line(&mut key).unwrap();let c=Cap(unhex(key.trim()).unwrap().try_into().unwrap());
  let mut s=Store::open(path,false).unwrap();
  let d=Document::new(&"x".repeat(1048576)).unwrap();let p=prep(&d,"book",None,0,"fault");
  if a[1]=="fault-before"||a[1]=="fault-after"{s.pause=if a[1]=="fault-before"{1}else{2};assert_eq!(s.commit(&c,&p),committed(1,1));}
  else if a[1]=="fault-check-before"{assert_eq!(s.gen().unwrap(),0);assert_eq!(s.counts().unwrap(),(0,0,0));assert_eq!(s.receipt(&c,"fault"),O::Unknown);assert!(s.snapshot(&c,"book").is_err());println!("PASS killed before commit: no published objects or receipt");}
  else{assert_eq!(s.gen().unwrap(),1);assert_eq!(s.counts().unwrap(),(16,1,1));assert_eq!(s.receipt(&c,"fault"),committed(1,1));assert_eq!(read(&mut s,&c,"book"),d);assert_eq!(s.commit(&c,&p),committed(1,1));assert_eq!(s.gen().unwrap(),1);println!("PASS killed after commit before response: durable receipt and complete content");}
 },
 _=>panic!("unsupported fixture command")
 }
}
