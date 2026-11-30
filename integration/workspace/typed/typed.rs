//! R5-005: typed document bindings; bounded native note editor.
#![forbid(unsafe_code)]
use sedrava_core::{parse,transition,Value,Program,model::Widget,runtime::{resolve,valid_state}};
use std::{io::{Read,Write},os::unix::{net::UnixStream,fs::{OpenOptionsExt,MetadataExt}},time::Duration,fs::{self,File,OpenOptions},path::Path};
const SOURCE:&str=include_str!("note.sdr");
const BINDINGS:&str=include_str!("note.bindings");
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
fn decode_read(b:&[u8])->Res<(u64,Value)>{
 if b.len()<14||b[0]!=1{return Err(Failure::Unknown)}
 let g=number(&b[1..9])?;if g>i64::MAX as u64{return Err(Failure::Unknown)}
 let n=u32::from_be_bytes(b[10..14].try_into().map_err(|_|Failure::Unknown)?) as usize;
 if n!=b.len()-14{return Err(Failure::Unknown)}
 Ok((g,decode_value(b[9],&b[14..])?))
}
fn decode_value(tag:u8,b:&[u8])->Res<Value>{
 match tag{1=>{let s=std::str::from_utf8(b).map_err(|_|Failure::Rejected)?;
 if s.chars().count()>1024{return Err(Failure::Rejected)}Ok(Value::Text(s.into()))},
 2 if b.len()==8=>Ok(Value::Int(i32::try_from(i64::from_be_bytes(b.try_into().map_err(|_|Failure::Rejected)?)).map_err(|_|Failure::Rejected)?)),
 _=>Err(Failure::Rejected)}
}
fn read(path:&str,cap:&Handle,object:u64,root:Option<u64>)->Res<(u64,Value)>{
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


type Binding=(String,u64,u8);
fn bindings(p:&Program,manifest:&str)->Res<Vec<Binding>>{
 let mut out=Vec::new();
 for line in manifest.lines(){
  let parts:Vec<_>=line.split('|').collect();if parts.len()!=3{return Err(Failure::Configuration)}
  let key=parts[0];let id=parts[1].parse::<u64>().map_err(|_|Failure::Configuration)?;
  let tag=match (parts[2],p.states.get(key)){("text",Some(Value::Text(_)))=>1,("int",Some(Value::Int(_)))=>2,_=>return Err(Failure::Configuration)};
  if id==0||id>i64::MAX as u64||out.iter().any(|(k,i,_):&Binding|k==key||*i==id){return Err(Failure::Configuration)}
  out.push((key.into(),id,tag));
 }
 if out.is_empty()||out.len()>8||out.len()!=p.states.len(){return Err(Failure::Configuration)}Ok(out)
}
fn app()->Res<(Program,Vec<Binding>)>{
 let p=parse(SOURCE).map_err(|_|Failure::Configuration)?;
 let b=bindings(&p,BINDINGS)?;
 if p.screens.len()!=1||p.has_navigation{return Err(Failure::Configuration)}
 for w in &p.screens.get("main").ok_or(Failure::Configuration)?.widgets{
  match w{Widget::Text(_)|Widget::Value(_)|Widget::Button{..}=>{},
  Widget::Input{state,..} if matches!(p.states.get(state),Some(Value::Text(_)))=>{},_=>return Err(Failure::Configuration)}
 }
 Ok((p,b))
}
fn tag(v:&Value)->Res<u8>{match v{Value::Text(_)=>Ok(1),Value::Int(_)=>Ok(2),_=>Err(Failure::Configuration)}}
fn bytes(v:&Value)->Res<Vec<u8>>{match v{Value::Text(s) if s.chars().count()<=1024=>Ok(s.as_bytes().to_vec()),Value::Int(i)=>Ok(i64::from(*i).to_be_bytes().to_vec()),_=>Err(Failure::Rejected)}}
fn snapshot(path:&str,p:&Program,b:&[Binding],caps:&[Handle],root:Option<u64>)->Res<(u64,sedrava_core::State)>{
 let mut state=p.states.clone();let mut generation=None;
 for ((key,id,t),cap) in b.iter().zip(caps){
  let(g,v)=read(path,cap,*id,root)?;
  if tag(&v)?!=*t||generation.is_some()&&generation!=Some(g){return Err(Failure::NotConfirmed)}
  generation=Some(g);state.insert(key.clone(),v);
 }
 if !valid_state(p,&state){return Err(Failure::Rejected)}Ok((generation.ok_or(Failure::Configuration)?,state))
}
fn write_body(id:&Handle,g:u64,b:&[Binding],caps:&[Handle],state:&sedrava_core::State)->Res<Vec<u8>>{
 let mut f=b"SDR1\x03".to_vec();f.extend(id);f.extend(g.to_be_bytes());f.push(b.len() as u8);
 for ((key,obj,t),cap) in b.iter().zip(caps){
  let v=state.get(key).ok_or(Failure::Configuration)?;if tag(v)?!=*t{return Err(Failure::Configuration)}
  let raw=bytes(v)?;f.extend(obj.to_be_bytes());f.extend(cap);f.push(*t);f.extend((raw.len() as u32).to_be_bytes());f.extend(raw);
 }Ok(f)
}
const MAX_FRAME:usize=46+8*(45+4096);
fn validate_frame(f:&[u8],p:&Program,b:&[Binding],caps:&[Handle])->Res<sedrava_core::State>{
 if f.len()<46||f.len()>MAX_FRAME||!f.starts_with(b"SDR1\x03")||f[45] as usize!=b.len()||number(&f[37..45])?>=i64::MAX as u64{return Err(Failure::Journal)}
 let mut state=p.states.clone();let mut pos=46;
 for ((key,obj,t),cap) in b.iter().zip(caps){
  let h=f.get(pos..pos+45).ok_or(Failure::Journal)?;
  if number(&h[..8])?!=*obj||h[8..40]!=*cap||h[40]!=*t{return Err(Failure::Journal)}
  let n=u32::from_be_bytes(h[41..45].try_into().map_err(|_|Failure::Journal)?) as usize;
  if n>4096{return Err(Failure::Journal)}
  pos+=45;let raw=f.get(pos..pos+n).ok_or(Failure::Journal)?;
  state.insert(key.clone(),decode_value(*t,raw)?);pos+=n;
 }
 if pos!=f.len()||!valid_state(p,&state){return Err(Failure::Journal)}Ok(state)
}
fn load(path:&Path,dir:&File,p:&Program,b:&[Binding],caps:&[Handle])->Res<Vec<u8>>{
 let f=OpenOptions::new().read(true).custom_flags(0x20000|0x800).open(path.join("pending.bin")).map_err(|_|Failure::Journal)?;
 let m=f.metadata().map_err(|_|Failure::Journal)?;
 if !m.is_file()||m.nlink()!=1||m.mode()&0o777!=0o600||m.len()>MAX_FRAME as u64{return Err(Failure::Journal)}
 let mut raw=Vec::new();(&f).take(MAX_FRAME as u64+1).read_to_end(&mut raw).map_err(|_|Failure::Journal)?;
 validate_frame(&raw,p,b,caps)?;f.sync_all().and_then(|_|dir.sync_all()).map_err(|_|Failure::Journal)?;Ok(raw)
}
fn encoded(s:&str)->String{s.as_bytes().iter().map(|x|format!("{x:02x}")).collect()}
fn output(p:&Program,b:&[Binding],state:&sedrava_core::State)->Res<()>{
 let values=resolve(p,state).map_err(|_|Failure::Rejected)?;
 println!("APP {}",encoded(&p.name));
 for (key,id,t) in b{println!("OBJECT {key} {id} {}",if *t==1{"text"}else{"int"});}
 for w in &p.screens.get("main").ok_or(Failure::Configuration)?.widgets{
  match w{Widget::Text(t)=>println!("TEXT {}",encoded(t)),
  Widget::Value(k)=>match values.get(k){Some(Value::Int(i))=>println!("INT {k} {i}"),Some(Value::Text(s))=>println!("TEXT_VALUE {k} {}",encoded(s)),_=>return Err(Failure::Configuration)},
  Widget::Input{state,label}=>println!("INPUT {state} {}",encoded(label)),
  Widget::Button{label,action}=>println!("BUTTON {action} {}",encoded(label)),_=>return Err(Failure::Configuration)}
 }Ok(())
}
fn input()->Res<Value>{
 let mut n=[0;4];std::io::stdin().read_exact(&mut n).map_err(|_|Failure::Rejected)?;
 let n=u32::from_be_bytes(n) as usize;if n>4096{return Err(Failure::Rejected)}
 let mut b=vec![0;n];std::io::stdin().read_exact(&mut b).map_err(|_|Failure::Rejected)?;
 decode_value(1,&b)
}
fn run()->Res<()>{
 let a:Vec<String>=std::env::args_os().map(|x|x.into_string().map_err(|_|Failure::Configuration)).collect::<Res<_>>()?;
 if a.len()<3{return Err(Failure::Configuration)}
 let(p,b)=app()?;let caps=(0..b.len()).map(|_|line_handle()).collect::<Res<Vec<_>>>()?;let sock=&a[1];
 match a[2].as_str(){
  "show"|"history"=>{
   let root=match(a[2].as_str(),a.len()){("show",3)=>None,("history",4)=>{let r=a[3].parse::<u64>().map_err(|_|Failure::Configuration)?;if r==0||r>i64::MAX as u64{return Err(Failure::Configuration)}Some(r)},_=>return Err(Failure::Configuration)};
   let(g,state)=snapshot(sock,&p,&b,&caps,root)?;println!("GENERATION {g}");output(&p,&b,&state)
  },
  "save"|"recover"|"test-prepare"=>{
   let recovering=a[2]=="recover";if a.len()!=if recovering{4}else{5}{return Err(Failure::Configuration)}
   let path=Path::new(&a[3]);let dir=directory(path)?;
   let body=if recovering{load(path,&dir,&p,&b,&caps)?}else{
    match fs::symlink_metadata(path.join("pending.bin")){Ok(_)=>return Err(Failure::PendingExists),Err(e) if e.kind()==std::io::ErrorKind::NotFound=>{},Err(_)=>return Err(Failure::Journal)}
    let expected=a[4].parse::<u64>().map_err(|_|Failure::Configuration)?;let id=line_handle()?;
    let(g,mut state)=snapshot(sock,&p,&b,&caps,None)?;
    if g!=expected{return Err(Failure::NotConfirmed)}
    for w in &p.screens.get("main").ok_or(Failure::Configuration)?.widgets{
     if let Widget::Input{state:key,..}=w{state.insert(key.clone(),input()?);}
    }
    if !valid_state(&p,&state){return Err(Failure::Rejected)}
    let(candidate,ok)=transition(&p,&state,"save").map_err(|_|Failure::Rejected)?;if !ok{return Err(Failure::Rejected)}
    let f=write_body(&id,g,&b,&caps,&candidate)?;validate_frame(&f,&p,&b,&caps)?;pending(path,&dir,&f)?;f
   };
   if a[2]=="test-prepare"{println!("DURABLE_PENDING");return Ok(())}
   let g=commit(sock,&body)?;if g!=number(&body[37..45])?.checked_add(1).ok_or(Failure::Unknown)?{return Err(Failure::Unknown)}
   println!("COMMITTED|{g}");Ok(())
  },
  _=>Err(Failure::Configuration)
 }
}
fn main(){if let Err(e)=run(){eprintln!("{e:?}");std::process::exit(1)}}
#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn manifest(){let(p,b)=app().unwrap();assert_eq!(b.len(),3);assert!(bindings(&p,"title|1|text\nbody|1|text\nrevision|2|int").is_err());assert!(bindings(&p,"title|1|int\nbody|2|text\nrevision|3|int").is_err());assert!(bindings(&p,"title|1|text").is_err());assert_eq!(sedrava_core::run_tests(&p).unwrap(),2);}
 #[test]fn frame(){let(p,b)=app().unwrap();let caps=[[1;32],[2;32],[3;32]];let f=write_body(&[4;32],1,&b,&caps,&p.states).unwrap();assert_eq!(validate_frame(&f,&p,&b,&caps).unwrap(),p.states);for i in 0..f.len(){assert!(validate_frame(&f[..i],&p,&b,&caps).is_err());}let mut x=f;x.push(0);assert!(validate_frame(&x,&p,&b,&caps).is_err());}
}
