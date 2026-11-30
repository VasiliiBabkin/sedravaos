//! R4-007: conservative, object-wide monotone labels and one mediated copy.
//! No raw confidential values returned to guest. Not general information-flow control.
use crate::{Res,execute,token,num,auth,begin,GUARD};
pub fn public_guard(id:i64)->String{
 format!("INSERT INTO guard VALUES(CASE WHEN NOT EXISTS(SELECT 1 FROM confidential WHERE object_id={id}) AND EXISTS(SELECT 1 FROM objects WHERE id={id} AND kind IN ('text','int')) THEN 1 ELSE 0 END);")
}
pub fn classify(db:&str,raw:&str)->Res<String>{
 let id=num(raw)?;
 execute(db,&format!("BEGIN IMMEDIATE; {GUARD} INSERT INTO guard VALUES((SELECT count(*) FROM objects WHERE id={id})); WITH RECURSIVE reachable(id) AS (SELECT {id} UNION SELECT p.target FROM provenance p JOIN reachable r ON p.source=r.id UNION SELECT d.segment FROM doc_segments d JOIN reachable r ON d.doc=r.id UNION SELECT d.doc FROM doc_segments d JOIN reachable r ON d.segment=r.id) INSERT OR IGNORE INTO confidential SELECT id FROM reachable; COMMIT;"),false)
}
pub fn copy(db:&str,a:&[String])->Res<String>{
 if a.len()!=5{return Err("copy GEN SOURCE READ_CAP TARGET WRITE_CAP".into())}
 let gen=num(&a[0])?;let src=num(&a[1])?;let sc=token(&a[2])?;let dst=num(&a[3])?;let dc=token(&a[4])?;
 if src==0||dst==0||src==dst{return Err("invalid copy objects".into())}
 // No data leaves SQLite. Type and existence checks precede publication.
 let sql=format!("{} {} {} INSERT INTO guard VALUES((SELECT count(*) FROM entries WHERE root=(SELECT root FROM state) AND object_id IN ({src},{dst}))-1); INSERT INTO guard VALUES((SELECT count(*) FROM objects a JOIN objects b ON a.kind=b.kind WHERE a.id={src} AND b.id={dst} AND a.kind IN ('text','int'))); INSERT INTO roots(parent) SELECT root FROM state; CREATE TEMP TABLE target(root INTEGER); INSERT INTO target VALUES(last_insert_rowid()); INSERT INTO entries SELECT (SELECT root FROM target),object_id,version FROM entries WHERE root=(SELECT root FROM state); INSERT INTO versions(object_id,payload) SELECT {dst},v.payload FROM entries e JOIN versions v ON e.version=v.id WHERE e.root=(SELECT root FROM state) AND e.object_id={src}; INSERT OR REPLACE INTO entries VALUES((SELECT root FROM target),{dst},last_insert_rowid()); INSERT INTO guard VALUES(CASE WHEN (SELECT count(*) FROM provenance)<4096 OR EXISTS(SELECT 1 FROM provenance WHERE source={src} AND target={dst}) THEN 1 ELSE 0 END); INSERT OR IGNORE INTO provenance VALUES({src},{dst}); WITH RECURSIVE reachable(id) AS (SELECT {dst} WHERE EXISTS(SELECT 1 FROM confidential WHERE object_id={src}) UNION SELECT p.target FROM provenance p JOIN reachable r ON p.source=r.id) INSERT OR IGNORE INTO confidential SELECT id FROM reachable; INSERT INTO authority_events(action,cap_id) SELECT 'write',id FROM caps WHERE token='{dc}'; UPDATE state SET root=(SELECT root FROM target),generation=generation+1; COMMIT;",begin(gen),auth(&sc,src,1),auth(&dc,dst,2));
 execute(db,&sql,false)
}
