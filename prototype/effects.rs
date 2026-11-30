//! R4-006: fixed synthetic external effect, separately durable from object history.
//! Trusted local dispatcher only. No arbitrary commands, URLs, paths or object payloads.
use crate::{Res,execute,token,num,GUARD};
use std::{io::{self,Write},fs::OpenOptions,os::unix::fs::{OpenOptionsExt,MetadataExt}};
const EXT:&str="CREATE TABLE IF NOT EXISTS effect_meta(singleton INTEGER PRIMARY KEY CHECK(singleton=1), version INTEGER NOT NULL CHECK(version=1), epoch INTEGER NOT NULL CHECK(epoch>=0), enabled INTEGER NOT NULL CHECK(enabled IN (0,1))); CREATE TABLE IF NOT EXISTS effects(id TEXT PRIMARY KEY NOT NULL, object_id INTEGER NOT NULL REFERENCES objects(id), cap_id INTEGER NOT NULL REFERENCES caps(id), status TEXT NOT NULL CHECK(status IN ('proposed','approved','dispatching','confirmed')), epoch INTEGER); INSERT OR IGNORE INTO effect_meta VALUES(1,1,0,0);";
fn id(s:&str)->Res<&str>{if s.len()!=64||!s.bytes().all(|x|x.is_ascii_digit()||(b'a'..=b'f').contains(&x)){return Err("invalid effect id".into())}Ok(s)}
fn guard()->String{format!("{GUARD} INSERT INTO guard VALUES((SELECT count(*) FROM effect_meta WHERE singleton=1 AND version=1));")}
fn live()->&'static str{"EXISTS(SELECT 1 FROM caps c JOIN live_caps l ON c.token=l.token WHERE c.id=effects.cap_id AND l.object_id=effects.object_id AND (l.rights & 1)=1) AND NOT EXISTS(SELECT 1 FROM confidential WHERE object_id=effects.object_id) AND EXISTS(SELECT 1 FROM objects WHERE id=effects.object_id AND kind IN ('text','int'))"}
pub fn init(db:&str)->Res<String>{execute(db,&format!("BEGIN IMMEDIATE; {EXT} COMMIT;"),false)}
pub fn policy(db:&str,enabled:&str)->Res<String>{
 if !matches!(enabled,"0"|"1"){return Err("invalid policy".into())}
 execute(db,&format!("BEGIN IMMEDIATE; {} INSERT INTO guard SELECT CASE WHEN epoch<9223372036854775807 THEN 1 ELSE 0 END FROM effect_meta; UPDATE effect_meta SET epoch=epoch+1,enabled={enabled}; COMMIT;",guard()),false)
}
pub fn propose(db:&str,args:&[String])->Res<String>{
 if args.len()!=3{return Err("effect proposal arguments".into())}
 let id=id(&args[0])?;let object=num(&args[1])?;if object==0{return Err("invalid object".into())}let t=token(&args[2])?;
 execute(db,&format!("BEGIN IMMEDIATE; {} INSERT INTO guard VALUES((SELECT count(*) FROM live_caps WHERE token='{t}' AND object_id={object} AND (rights & 1)=1)); INSERT INTO guard VALUES(CASE WHEN NOT EXISTS(SELECT 1 FROM confidential WHERE object_id={object}) AND EXISTS(SELECT 1 FROM objects WHERE id={object} AND kind IN ('text','int')) THEN 1 ELSE 0 END); INSERT INTO guard VALUES(CASE WHEN (SELECT count(*) FROM effects)<1024 OR EXISTS(SELECT 1 FROM effects WHERE id='{id}') THEN 1 ELSE 0 END); INSERT OR IGNORE INTO effects(id,object_id,cap_id,status) SELECT '{id}',{object},id,'proposed' FROM caps WHERE token='{t}'; INSERT INTO guard VALUES((SELECT count(*) FROM effects JOIN caps ON caps.id=effects.cap_id WHERE effects.id='{id}' AND effects.object_id={object} AND caps.token='{t}')); SELECT CASE status WHEN 'dispatching' THEN 'IN_FLIGHT_OR_UNKNOWN' ELSE upper(status) END FROM effects WHERE id='{id}'; COMMIT;",guard()),false)
}
pub fn approve(db:&str,raw:&str)->Res<String>{
 let id=id(raw)?;
 execute(db,&format!("BEGIN IMMEDIATE; {} INSERT INTO guard VALUES((SELECT count(*) FROM effects WHERE id='{id}' AND status='proposed' AND {} AND (SELECT enabled FROM effect_meta)=1)); UPDATE effects SET status='approved',epoch=(SELECT epoch FROM effect_meta) WHERE id='{id}'; COMMIT;",guard(),live()),false)
}
pub fn status(db:&str,raw:&str)->Res<String>{
 let id=id(raw)?;
 execute(db,&format!("BEGIN IMMEDIATE; {} INSERT INTO guard VALUES((SELECT count(*) FROM effects WHERE id='{id}')); SELECT CASE status WHEN 'dispatching' THEN 'IN_FLIGHT_OR_UNKNOWN' ELSE upper(status) END FROM effects WHERE id='{id}'; COMMIT;",guard()),false)
}
fn pause(marker:&str)->Res<()>{
 println!("{marker}");io::stdout().flush().map_err(|_|"marker failed")?;
 let mut s=String::new();let _=io::stdin().read_line(&mut s);
 Err("test interrupted".into())
}
pub fn dispatch(db:&str,raw:&str,failpoint:u8)->Res<String>{
 let id=id(raw)?;
 // The durable claim is the authorization linearization point. Revocation or
 // policy changes after it cannot cancel an already authorized in-flight effect.
 execute(db,&format!("BEGIN IMMEDIATE; {} INSERT INTO guard VALUES((SELECT count(*) FROM effects WHERE id='{id}' AND status='approved' AND {} AND epoch=(SELECT epoch FROM effect_meta) AND (SELECT enabled FROM effect_meta)=1)); UPDATE effects SET status='dispatching' WHERE id='{id}'; COMMIT;",guard(),live()),false)?;
 if failpoint==1{pause("CLAIMED")?;}
 // Only a pre-created synthetic sink beside the trusted database is supported.
 // Linux O_NOFOLLOW. Never create, truncate, or accept a guest-supplied path.
 let mut sink=OpenOptions::new().append(true).custom_flags(0x20000|0x800).open(format!("{db}.effect-sink")).map_err(|_|"effect outcome unknown")?;
 let m=sink.metadata().map_err(|_|"effect outcome unknown")?;
 if !m.is_file()||m.nlink()!=1||m.mode()&0o077!=0{return Err("effect outcome unknown".into())}
 sink.write_all(format!("{id}\n").as_bytes()).and_then(|_|sink.sync_all()).map_err(|_|"effect outcome unknown")?;
 if failpoint==2{pause("ACTED")?;}
 execute(db,&format!("BEGIN IMMEDIATE; {} INSERT INTO guard VALUES((SELECT count(*) FROM effects WHERE id='{id}' AND status='dispatching')); UPDATE effects SET status='confirmed' WHERE id='{id}'; COMMIT;",guard()),false)?;
 Ok("CONFIRMED\n".into())
}
