//! R5-001: fixed-catalog native terminal workspace, with durable single-int bindings.
#![forbid(unsafe_code)]
use sedrava_core::{parse,transition,Value,Program,model::Widget,runtime::{resolve,valid_state}};
use std::{io::{Read,Write},os::unix::{net::UnixStream,fs::{OpenOptionsExt,MetadataExt}},time::Duration,fs::{self,File,OpenOptions},path::Path};
const COUNTER:&str=include_str!("workspace_counter.sdr");
const STOCK:&str=include_str!("workspace_stock.sdr");
type Handle=[u8;32];
#[derive(Debug,PartialEq,Eq)]
enum Failure{Invalid,Unsupported,NotConfirmed,Unknown,Rejected,Configuration,PendingExists,Journal}
type Res<T>=Result<T,Failure>;
fn hex(s:&str)->Res<Handle>{
 if s.len()!=64||!s.bytes().all(|b|b.is_ascii_hexdigit()){return Err(Failure::Configuration)}
 let mut out=[0;32];for(i,x)in out.iter_mut().enumerate(){*x=u8::from_str_radix(&s[i*2..i*2+2],16).map_err(|_|Failure::Configuration)?;}Ok(out)
}
fn exchange(path:&str,body:&[u8])->Res<Vec<u8>>{
 let mut s=UnixStream::connect(path).map_err(|_|Failure::Unknown)?;
 s.set_read_timeout(Some(Duration::from_secs(10))).map_err(|_|Failure::Unknown)?;
 s.set_write_timeout(Some(Duration::from_secs(10))).map_err(|_|Failure::Unknown)?;
 s.write_all(&(body.len() as u32).to_be_bytes()).and_then(|_|s.write_all(body)).map_err(|_|Failure::Unknown)?;
 let mut h=[0;5];s.read_exact(&mut h).map_err(|_|Failure::Unknown)?;
 let n=u32::from_be_bytes(h[1..].try_into().map_err(|_|Failure::Unknown)?) as usize;
 if n>65550{return Err(Failure::Unknown)}let mut out=vec![0;n];s.read_exact(&mut out).map_err(|_|Failure::Unknown)?;
 if h[0]==0{return Ok(out)}if n!=0{return Err(Failure::Unknown)}
 Err(match h[0]{1=>Failure::Invalid,2=>Failure::Unsupported,3=>Failure::NotConfirmed,_=>Failure::Unknown})
}
fn number(bytes:&[u8])->Res<u64>{Ok(u64::from_be_bytes(bytes.try_into().map_err(|_|Failure::Unknown)?))}
fn decode_read(b:&[u8])->Res<(u64,i32)>{
 if b.len()!=22||b[0]!=1||b[9]!=2||b[10..14]!=[0,0,0,8]{return Err(Failure::Unknown)}
 let gen=number(&b[1..9])?;if gen>i64::MAX as u64{return Err(Failure::Unknown)}
 let v=i64::from_be_bytes(b[14..22].try_into().map_err(|_|Failure::Unknown)?);
 Ok((gen,i32::try_from(v).map_err(|_|Failure::Configuration)?))
}
fn read(path:&str,cap:&Handle,object:u64,root:Option<u64>)->Res<(u64,i32)>{
 let mut body=b"SDR1".to_vec();body.push(if root.is_some(){2}else{1});body.extend(object.to_be_bytes());body.extend(cap);
 if let Some(r)=root{body.extend(r.to_be_bytes())}decode_read(&exchange(path,&body)?)
}
fn write_body(id:&Handle,gen:u64,object:u64,cap:&Handle,value:i32)->Vec<u8>{
 let mut b=b"SDR1\x03".to_vec();b.extend(id);b.extend(gen.to_be_bytes());b.push(1);b.extend(object.to_be_bytes());b.extend(cap);b.push(2);b.extend(8u32.to_be_bytes());b.extend(i64::from(value).to_be_bytes());b
}
fn commit(path:&str,body:&[u8])->Res<u64>{
 let b=exchange(path,body)?;if b.len()!=9||b[0]!=2{return Err(Failure::Unknown)}
 let g=number(&b[1..])?;if g==0||g>i64::MAX as u64{return Err(Failure::Unknown)}Ok(g)
}
fn app(name:&str)->Res<(Program,u64,String)>{
 let (src,id,key)=match name{"counter"=>(COUNTER,1,"count"),"stock"=>(STOCK,2,"stock"),_=>return Err(Failure::Configuration)};
 let p=parse(src).map_err(|_|Failure::Configuration)?;
 if p.states.len()!=1||p.states.get(key)!=Some(&Value::Int(0))||p.screens.len()!=1||p.has_navigation{return Err(Failure::Configuration)}
 for w in &p.screens.get("main").ok_or(Failure::Configuration)?.widgets{
  match w{Widget::Text(_)|Widget::Value(_)|Widget::Button{..}=>{},_=>return Err(Failure::Configuration)}
 }
 Ok((p,id,key.into()))
}
fn state(p:&Program,key:&str,v:i32)->Res<sedrava_core::State>{
 let mut state=p.states.clone();state.insert(key.into(),Value::Int(v));if !valid_state(p,&state){return Err(Failure::Rejected)}Ok(state)
}
fn screen(p:&Program,key:&str,v:i32)->Res<()>{
 let state=state(p,key,v)?;let values=resolve(p,&state).map_err(|_|Failure::Rejected)?;
 println!("APP {}",p.name);
 for w in &p.screens.get("main").ok_or(Failure::Configuration)?.widgets{
  match w{Widget::Text(t)=>println!("TEXT {t}"),Widget::Value(k)=>match values.get(k){Some(Value::Int(i))=>println!("VALUE {k}={i}"),_=>return Err(Failure::Configuration)},
   Widget::Button{label,action}=>println!("BUTTON {action} | {label}"),_=>return Err(Failure::Configuration)}
 }Ok(())
}
fn prepare(path:&str,cap:&Handle,object:u64,id:&Handle,p:&Program,key:&str,action:&str)->Res<Vec<u8>>{
 if !p.screens.get("main").ok_or(Failure::Configuration)?.widgets.iter().any(|w|matches!(w,Widget::Button{action:a,..} if a==action)){return Err(Failure::Rejected)}
 let(gen,v)=read(path,cap,object,None)?;let old=state(p,key,v)?;
 let(candidate,accepted)=transition(p,&old,action).map_err(|_|Failure::Rejected)?;
 if !accepted{return Err(Failure::Rejected)}
 let Some(Value::Int(next))=candidate.get(key)else{return Err(Failure::Configuration)};
 Ok(write_body(id,gen,object,cap,*next))
}
// A trusted operator provisions one private slot per logical action. Never overwrite
// an unresolved slot. A partial journal is quarantined, not repaired/recomputed.
// The exact frame contains the bearer; this is a PRIVATE synthetic test fixture.
fn directory(path:&Path)->Res<File>{
 let m=fs::symlink_metadata(path).map_err(|_|Failure::Journal)?;
 if !m.is_dir()||m.mode()&0o777!=0o700{return Err(Failure::Journal)}
 // O_DIRECTORY | O_NOFOLLOW (Linux); ancestors trusted.
 let f=OpenOptions::new().read(true).custom_flags(0x10000|0x20000).open(path).map_err(|_|Failure::Journal)?;
 let actual=f.metadata().map_err(|_|Failure::Journal)?;
 if actual.dev()!=m.dev()||actual.ino()!=m.ino(){return Err(Failure::Journal)}
 Ok(f)
}
fn pending(path:&Path,dir:&File,body:&[u8])->Res<()>{
 let mut f=OpenOptions::new().write(true).create_new(true).mode(0o600).open(path.join("pending.bin")).map_err(|e|if e.kind()==std::io::ErrorKind::AlreadyExists{Failure::PendingExists}else{Failure::Journal})?;
 f.write_all(body).and_then(|_|f.sync_all()).and_then(|_|dir.sync_all()).map_err(|_|Failure::Journal)
}
fn load(path:&Path,dir:&File)->Res<Vec<u8>>{
 let f=OpenOptions::new().read(true).custom_flags(0x20000|0x800).open(path.join("pending.bin")).map_err(|_|Failure::Journal)?;
 let m=f.metadata().map_err(|_|Failure::Journal)?;
 if !m.is_file()||m.nlink()!=1||m.mode()&0o777!=0o600||m.len()!=99{return Err(Failure::Journal)}
 let mut b=Vec::new();(&f).take(100).read_to_end(&mut b).map_err(|_|Failure::Journal)?;
 if b.len()!=99||!b.starts_with(b"SDR1\x03")||b[45]!=1||b[86]!=2||b[87..91]!=[0,0,0,8]{return Err(Failure::Journal)}
 let generation=number(&b[37..45])?;let obj=number(&b[46..54])?;
 if generation>i64::MAX as u64||obj==0||obj>i64::MAX as u64{return Err(Failure::Journal)}
 let value=i64::from_be_bytes(b[91..99].try_into().map_err(|_|Failure::Journal)?);
 if i32::try_from(value).is_err(){return Err(Failure::Journal)}
 // Durability before any send, including recovery of a complete pre-sync frame.
 f.sync_all().and_then(|_|dir.sync_all()).map_err(|_|Failure::Journal)?;Ok(b)
}
fn line_handle()->Res<Handle>{
 let mut input=[0u8;65];std::io::stdin().read_exact(&mut input).map_err(|_|Failure::Configuration)?;
 if input[64]!=b'\n'{return Err(Failure::Configuration)}
 hex(std::str::from_utf8(&input[..64]).map_err(|_|Failure::Configuration)?)
}
fn run()->Res<()>{
 let a:Vec<String>=std::env::args_os().map(|x|x.into_string().map_err(|_|Failure::Configuration)).collect::<Res<_>>()?;
 if a.len()==2&&a[1]=="catalog"{for n in ["counter","stock"]{let(p,_,_)=app(n)?;println!("{n} | {}",p.name);}return Ok(())}
 if a.len()<4{return Err(Failure::Configuration)}
 let (p,obj,key)=app(&a[2])?;let socket=&a[1];let cap=line_handle()?;
 match a[3].as_str(){
  "show" if a.len()==4=>{let(g,v)=read(socket,&cap,obj,None)?;println!("OBJECT {obj} GENERATION {g}");screen(&p,&key,v)},
  "history" if a.len()==5=>{let root=a[4].parse::<u64>().map_err(|_|Failure::Configuration)?;if root==0||root>i64::MAX as u64{return Err(Failure::Configuration)}let(_,v)=read(socket,&cap,obj,Some(root))?;println!("HISTORY root={root} {key}={v}");Ok(())},
  "act"|"recover"=>{
   if (a[3]=="act"&&a.len()!=6)||(a[3]=="recover"&&a.len()!=5){return Err(Failure::Configuration)}
   let path=Path::new(&a[4]);let dir=directory(path)?;
   let body=if a[3]=="recover"{
    let b=load(path,&dir)?;if number(&b[46..54])?!=obj||b[54..86]!=cap{return Err(Failure::Journal)}
    let v=i64::from_be_bytes(b[91..99].try_into().map_err(|_|Failure::Journal)?);
    state(&p,&key,i32::try_from(v).map_err(|_|Failure::Journal)?)?;b
   }else{
    match fs::symlink_metadata(path.join("pending.bin")){Ok(_)=>return Err(Failure::PendingExists),Err(e) if e.kind()==std::io::ErrorKind::NotFound=>{},Err(_)=>return Err(Failure::Journal)}
    let id=line_handle()?;let b=prepare(socket,&cap,obj,&id,&p,&key,&a[5])?;pending(path,&dir,&b)?;b
   };
   let g=commit(socket,&body)?;if g!=number(&body[37..45])?.checked_add(1).ok_or(Failure::Unknown)?{return Err(Failure::Unknown)}
   let v=i64::from_be_bytes(body[91..99].try_into().map_err(|_|Failure::Journal)?);
   println!("COMMITTED|{g}|{v}");Ok(())
  },
  _=>Err(Failure::Configuration)
 }
}
fn main(){if let Err(e)=run(){eprintln!("{e:?}");std::process::exit(1)}}
#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn real_catalog(){for name in ["counter","stock"]{let(p,_,_)=app(name).unwrap();assert_eq!(sedrava_core::run_tests(&p).unwrap(),2);}assert!(app("unknown").is_err());}
 #[test]fn bounds(){let(p,_,k)=app("stock").unwrap();assert!(state(&p,&k,5).is_ok());assert!(state(&p,&k,6).is_err());let st=state(&p,&k,5).unwrap();assert!(!transition(&p,&st,"receive").unwrap().1);}
}
