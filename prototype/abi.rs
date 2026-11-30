//! Experimental binary guest ABI v1. No raw SQL, host path, or admin operation.
use crate::{Res, num, put_once, cap_read_snapshot};
const MAX:usize=4_300_000;
#[derive(PartialEq,Debug)] enum Error{Invalid,Unsupported}
type Parsed<T>=Result<T,Error>;
struct Cursor<'a>{bytes:&'a[u8],pos:usize}
impl<'a> Cursor<'a>{
 fn take(&mut self,n:usize)->Parsed<&'a[u8]>{let end=self.pos.checked_add(n).ok_or(Error::Invalid)?;let v=self.bytes.get(self.pos..end).ok_or(Error::Invalid)?;self.pos=end;Ok(v)}
 fn u8(&mut self)->Parsed<u8>{Ok(self.take(1)?[0])}
 fn u32(&mut self)->Parsed<u32>{Ok(u32::from_be_bytes(self.take(4)?.try_into().map_err(|_|Error::Invalid)?))}
 fn u64(&mut self)->Parsed<i64>{let n=u64::from_be_bytes(self.take(8)?.try_into().map_err(|_|Error::Invalid)?);i64::try_from(n).map_err(|_|Error::Invalid)}
 fn positive(&mut self)->Parsed<i64>{let n=self.u64()?;if n==0{Err(Error::Invalid)}else{Ok(n)}}
 fn handle(&mut self)->Parsed<String>{Ok(self.take(32)?.iter().map(|b|format!("{b:02x}")).collect())}
}
enum Request{Read{object:i64,cap:String,root:Option<i64>},Write(Vec<String>)}
fn decode(body:&[u8])->Parsed<Request>{
 if body.len()>MAX{return Err(Error::Invalid)}
 let mut c=Cursor{bytes:body,pos:0};
 if c.take(3)?!=b"SDR"{return Err(Error::Invalid)}
 if c.u8()?!=b'1'{return Err(Error::Unsupported)}
 let op=c.u8()?;
 let request=match op{
  1|2=>{let object=c.positive()?;let cap=c.handle()?;let root=if op==2{Some(c.positive()?)}else{None};Request::Read{object,cap,root}},
  3=>{let id=c.handle()?;let gen=c.u64()?;let count=c.u8()? as usize;if !(1..=32).contains(&count){return Err(Error::Invalid)}
      let mut a=vec![id,gen.to_string()];let mut seen=std::collections::HashSet::new();
      for _ in 0..count{let object=c.positive()?;if !seen.insert(object){return Err(Error::Invalid)}let cap=c.handle()?;let ty=c.u8()?;let len=c.u32()? as usize;if len>65536{return Err(Error::Invalid)}let raw=c.take(len)?;
        let (kind,value)=match ty{1=>("text",std::str::from_utf8(raw).map_err(|_|Error::Invalid)?.to_owned()),2 if len==8=>("int",i64::from_be_bytes(raw.try_into().map_err(|_|Error::Invalid)?).to_string()),_=>return Err(Error::Invalid)};
        a.extend([object.to_string(),kind.into(),value,cap]);
      }Request::Write(a)},
  _=>return Err(Error::Unsupported)
 };
 if c.pos!=body.len(){return Err(Error::Invalid)}Ok(request)
}
fn unhex(s:&str)->Res<Vec<u8>>{if s.len()%2!=0||!s.bytes().all(|b|b.is_ascii_hexdigit()){return Err("invalid result".into())}
 (0..s.len()).step_by(2).map(|i|u8::from_str_radix(&s[i..i+2],16).map_err(|_|"invalid hex".into())).collect()}
fn value_response(raw:&str)->Res<Vec<u8>>{
 let mut p=raw.strip_suffix('\n').ok_or("missing row")?.split('|');
 let gen=num(p.next().ok_or("generation")?)?;
 let kind=p.next().ok_or("kind")?;
 let payload=unhex(p.next().ok_or("payload")?)?;if p.next().is_some(){return Err("extra row fields".into())}
 let (tag,bytes)=match kind{"text"=>{std::str::from_utf8(&payload).map_err(|_|"bad text")?;(1,payload)},"int"=>{let n=std::str::from_utf8(&payload).map_err(|_|"bad int")?.parse::<i64>().map_err(|_|"bad int")?;(2,n.to_be_bytes().to_vec())},_=>return Err("bad type".into())};
 let mut out=vec![1];out.extend_from_slice(&(gen as u64).to_be_bytes());out.push(tag);out.extend_from_slice(&(bytes.len() as u32).to_be_bytes());out.extend(bytes);Ok(out)
}
fn run(db:&str,req:Request)->Res<Vec<u8>>{
 match req{
  Request::Read{object,cap,root}=>value_response(&cap_read_snapshot(db,&cap,object,root)?),
  Request::Write(a)=>{let r=put_once(db,&a,false)?;let gen=num(r.strip_prefix("COMMITTED|").and_then(|s|s.strip_suffix('\n')).ok_or("invalid receipt")?)?;let mut out=vec![2];out.extend_from_slice(&(gen as u64).to_be_bytes());Ok(out)}
 }
}
pub fn dispatch(db:&str,body:&[u8])->(u8,Vec<u8>){
 if body.starts_with(b"SDR1")&&matches!(body.get(4),Some(5..=8)){return crate::documents::dispatch(db,body)}
 // Status 3 is deliberately NOT "definitely not committed"; previous attempts
 // or an I/O error can leave an unknown outcome. Never return internal errors.
 match decode(body){Err(Error::Invalid)=>(1,vec![]),Err(Error::Unsupported)=>(2,vec![]),Ok(req)=>match run(db,req){Ok(v)=>(0,v),Err(_)=>(3,vec![])}}
}
// Separate observer profile; no generation, history, writes or delegation.
pub fn observe(db:&str,body:&[u8])->(u8,Vec<u8>){
 if body.len()!=45||!body.starts_with(b"SDR1\x04"){return (1,vec![])}
 let result=(||->Res<Vec<u8>>{
  let mut c=Cursor{bytes:body,pos:5};
  let id=c.positive().map_err(|_|"invalid id")?;
  let cap=c.handle().map_err(|_|"invalid handle")?;
  let raw=crate::cap_read(db,&cap,id,None)?;
  let typed=value_response(&format!("0|{raw}"))?;
  let mut out=vec![3];out.extend_from_slice(&typed[9..]);Ok(out)
 })();
 match result{Ok(v)=>(0,v),Err(_)=>(3,vec![])}
}
#[cfg(test)]
mod tests{
 use super::*;
 #[test] fn fuzz_decoder(){let mut seed=0x12345678u32;for i in 0..20000{let mut b=if i%2==0{b"SDR1".to_vec()}else{vec![]};for _ in 0..i%160{seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;b.push(seed as u8)}let _=decode(&b);}}
 #[test] fn truncated_and_trailing(){let mut b=b"SDR1\x01".to_vec();b.extend(1u64.to_be_bytes());b.extend([7;32]);assert!(decode(&b).is_ok());for i in 0..b.len(){assert!(decode(&b[..i]).is_err());}b.push(0);assert!(decode(&b).is_err());}
 #[test] fn response_types(){assert_eq!(value_response("1|text|\n").unwrap(),[1,0,0,0,0,0,0,0,1,1,0,0,0,0]);assert!(value_response("1|text|FF\n").is_err());assert!(value_response("1|int|FFFFFFFF\n").is_err());}
}
