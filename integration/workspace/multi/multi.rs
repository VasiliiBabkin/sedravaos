//! R5-004 experimental multi-object Sedrava adapter, trusted fixed binding.
#![forbid(unsafe_code)]
use sedrava_core::{parse,transition,Value,Program,model::Widget,runtime::{resolve,valid_state}};
use std::{io::{Read,Write},os::unix::{net::UnixStream,fs::{OpenOptionsExt,MetadataExt}},time::Duration,fs::{self,File,OpenOptions},path::Path};
const SOURCE:&str=include_str!("transfer.sdr");
const BINDINGS:&str=include_str!("transfer.bindings");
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
fn commit(path:&str,body:&[u8])->Res<u64>{
 let b=exchange(path,body)?;if b.len()!=9||b[0]!=2{return Err(Failure::Unknown)}
 let g=number(&b[1..])?;if g==0||g>i64::MAX as u64{return Err(Failure::Unknown)}Ok(g)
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
fn line_handle()->Res<Handle>{
 let mut input=[0u8;65];std::io::stdin().read_exact(&mut input).map_err(|_|Failure::Configuration)?;
 if input[64]!=b'\n'{return Err(Failure::Configuration)}
 hex(std::str::from_utf8(&input[..64]).map_err(|_|Failure::Configuration)?)
}

type Binding=(String,u64);
fn app()->Res<(Program,Vec<Binding>)>{
 let p=parse(SOURCE).map_err(|_|Failure::Configuration)?;
 let mut bindings=Vec::new();
 for line in BINDINGS.lines(){
  let (key,id)=line.split_once('=').ok_or(Failure::Configuration)?;
  let id=id.parse::<u64>().map_err(|_|Failure::Configuration)?;
  if id==0||id>i64::MAX as u64||!matches!(p.states.get(key),Some(Value::Int(_)))||bindings.iter().any(|(k,i):&Binding|k==key||*i==id){return Err(Failure::Configuration)}
  bindings.push((key.into(),id));
 }
 if bindings.len()!=2||p.states.len()!=bindings.len()||p.screens.len()!=1||p.has_navigation{return Err(Failure::Configuration)}
 for w in &p.screens.get("main").ok_or(Failure::Configuration)?.widgets{
  if !matches!(w,Widget::Text(_)|Widget::Value(_)|Widget::Button{..}){return Err(Failure::Configuration)}
 }
 Ok((p,bindings))
}
fn snapshot(path:&str,p:&Program,bindings:&[Binding],caps:&[Handle],root:Option<u64>)->Res<(u64,sedrava_core::State)>{
 let mut state=p.states.clone();let mut generation=None;
 for ((key,id),cap) in bindings.iter().zip(caps){
  let (g,v)=read(path,cap,*id,root)?;
  if generation.is_some()&&generation!=Some(g){return Err(Failure::NotConfirmed)}
  generation=Some(g);state.insert(key.clone(),Value::Int(v));
 }
 if !valid_state(p,&state){return Err(Failure::Rejected)}
 Ok((generation.ok_or(Failure::Configuration)?,state))
}
fn write_body(id:&Handle,g:u64,bindings:&[Binding],caps:&[Handle],state:&sedrava_core::State)->Res<Vec<u8>>{
 let mut b=b"SDR1\x03".to_vec();b.extend(id);b.extend(g.to_be_bytes());b.push(bindings.len() as u8);
 for ((key,obj),cap) in bindings.iter().zip(caps){
  let Some(Value::Int(v))=state.get(key)else{return Err(Failure::Configuration)};
  b.extend(obj.to_be_bytes());b.extend(cap);b.push(2);b.extend(8u32.to_be_bytes());b.extend(i64::from(*v).to_be_bytes());
 }
 Ok(b)
}
fn validate_frame(b:&[u8],p:&Program,bindings:&[Binding],caps:&[Handle])->Res<sedrava_core::State>{
 if b.len()!=46+53*bindings.len()||!b.starts_with(b"SDR1\x03")||b[45] as usize!=bindings.len()||number(&b[37..45])?>=i64::MAX as u64{return Err(Failure::Journal)}
 let mut state=p.states.clone();
 for (i,((key,obj),cap)) in bindings.iter().zip(caps).enumerate(){
  let pos=46+53*i;
  if number(&b[pos..pos+8])?!=*obj||b[pos+8..pos+40]!=*cap||b[pos+40]!=2||b[pos+41..pos+45]!=[0,0,0,8]{return Err(Failure::Journal)}
  let v=i64::from_be_bytes(b[pos+45..pos+53].try_into().map_err(|_|Failure::Journal)?);
  state.insert(key.clone(),Value::Int(i32::try_from(v).map_err(|_|Failure::Journal)?));
 }
 if !valid_state(p,&state){return Err(Failure::Rejected)}
 Ok(state)
}
fn load(path:&Path,dir:&File,p:&Program,bindings:&[Binding],caps:&[Handle])->Res<Vec<u8>>{
 let f=OpenOptions::new().read(true).custom_flags(0x20000|0x800).open(path.join("pending.bin")).map_err(|_|Failure::Journal)?;
 let m=f.metadata().map_err(|_|Failure::Journal)?;let n=46+53*bindings.len();
 if !m.is_file()||m.nlink()!=1||m.mode()&0o777!=0o600||m.len()!=n as u64{return Err(Failure::Journal)}
 let mut b=Vec::new();(&f).take((n+1) as u64).read_to_end(&mut b).map_err(|_|Failure::Journal)?;
 validate_frame(&b,p,bindings,caps)?;
 f.sync_all().and_then(|_|dir.sync_all()).map_err(|_|Failure::Journal)?;Ok(b)
}
fn output(p:&Program,state:&sedrava_core::State)->Res<()>{
 let values=resolve(p,state).map_err(|_|Failure::Rejected)?;
 println!("APP {}",p.name);
 for w in &p.screens.get("main").ok_or(Failure::Configuration)?.widgets{
  match w{Widget::Text(t)=>println!("TEXT {t}"),Widget::Value(k)=>match values.get(k){Some(Value::Int(i))=>println!("VALUE {k}={i}"),_=>return Err(Failure::Configuration)},Widget::Button{label,action}=>println!("BUTTON {action} | {label}"),_=>return Err(Failure::Configuration)}
 }Ok(())
}
fn run()->Res<()>{
 let a:Vec<String>=std::env::args_os().map(|x|x.into_string().map_err(|_|Failure::Configuration)).collect::<Res<_>>()?;
 if a.len()<3{return Err(Failure::Configuration)}
 let(p,bindings)=app()?;let caps=vec![line_handle()?,line_handle()?];let socket=&a[1];
 match a[2].as_str(){
  "show"|"history"=>{
   let root=match(a[2].as_str(),a.len()){("show",3)=>None,("history",4)=>{let r=a[3].parse::<u64>().map_err(|_|Failure::Configuration)?;if r==0||r>i64::MAX as u64{return Err(Failure::Configuration)}Some(r)},_=>return Err(Failure::Configuration)};
   let(g,state)=snapshot(socket,&p,&bindings,&caps,root)?;
   println!("GENERATION {g}");output(&p,&state)
  },
  "act"|"recover"|"test-prepare"=>{
   let recovering=a[2]=="recover";
   if a.len()!=if recovering{4}else{5}{return Err(Failure::Configuration)}
   let path=Path::new(&a[3]);let dir=directory(path)?;
   let body=if recovering{load(path,&dir,&p,&bindings,&caps)?}else{
    match fs::symlink_metadata(path.join("pending.bin")){Ok(_)=>return Err(Failure::PendingExists),Err(e) if e.kind()==std::io::ErrorKind::NotFound=>{},Err(_)=>return Err(Failure::Journal)}
    let action=&a[4];
    if !p.screens.get("main").ok_or(Failure::Configuration)?.widgets.iter().any(|w|matches!(w,Widget::Button{action:a,..} if a==action)){return Err(Failure::Rejected)}
    let id=line_handle()?;let(g,state)=snapshot(socket,&p,&bindings,&caps,None)?;
    let(candidate,accepted)=transition(&p,&state,action).map_err(|_|Failure::Rejected)?;
    if !accepted{return Err(Failure::Rejected)}
    let b=write_body(&id,g,&bindings,&caps,&candidate)?;
    validate_frame(&b,&p,&bindings,&caps)?;
    pending(path,&dir,&b)?;b
   };
   if a[2]=="test-prepare"{println!("DURABLE_PENDING");return Ok(())}
   let g=commit(socket,&body)?;if g!=number(&body[37..45])?.checked_add(1).ok_or(Failure::Unknown)?{return Err(Failure::Unknown)}
   println!("COMMITTED|{g}");Ok(())
  },
  _=>Err(Failure::Configuration)
 }
}
fn main(){if let Err(e)=run(){eprintln!("{e:?}");std::process::exit(1)}}
#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn declarations(){let(p,b)=app().unwrap();assert_eq!(b.len(),2);assert_eq!(sedrava_core::run_tests(&p).unwrap(),2);}
 #[test]fn frame(){let(p,b)=app().unwrap();let caps=[[1;32],[2;32]];let mut f=write_body(&[3;32],1,&b,&caps,&p.states).unwrap();assert_eq!(f.len(),152);assert_eq!(validate_frame(&f,&p,&b,&caps).unwrap(),p.states);f[107]^=1;assert!(validate_frame(&f,&p,&b,&caps).is_err());}
}
