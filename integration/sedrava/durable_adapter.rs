//! Research vertical slice: actual Sedrava runtime, one int state bound by trusted host.
#![forbid(unsafe_code)]
use sedrava_core::{parse,transition,Value};
use std::{io::{Read,Write},os::unix::{net::UnixStream,fs::{OpenOptionsExt,MetadataExt}},time::Duration,fs::{self,File,OpenOptions},path::Path};
const SOURCE:&str=include_str!("counter.sdr");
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
fn read(path:&str,cap:&Handle,object:u64)->Res<(u64,i32)>{
 let mut body=b"SDR1\x01".to_vec();body.extend(object.to_be_bytes());body.extend(cap);decode_read(&exchange(path,&body)?)
}
fn write_body(id:&Handle,gen:u64,object:u64,cap:&Handle,value:i32)->Vec<u8>{
 let mut b=b"SDR1\x03".to_vec();b.extend(id);b.extend(gen.to_be_bytes());b.push(1);b.extend(object.to_be_bytes());b.extend(cap);b.push(2);b.extend(8u32.to_be_bytes());b.extend(i64::from(value).to_be_bytes());b
}
fn commit(path:&str,body:&[u8])->Res<u64>{
 let b=exchange(path,body)?;if b.len()!=9||b[0]!=2{return Err(Failure::Unknown)}
 let g=number(&b[1..])?;if g==0||g>i64::MAX as u64{return Err(Failure::Unknown)}Ok(g)
}
fn prepare(path:&str,cap:&Handle,object:u64,id:&Handle,action:&str)->Res<(Vec<u8>,i32)>{
 let program=parse(SOURCE).map_err(|_|Failure::Configuration)?;
 if program.states.len()!=1||program.states.get("count")!=Some(&Value::Int(0)){return Err(Failure::Configuration)}
 let(gen,count)=read(path,cap,object)?;let mut state=program.states.clone();state.insert("count".into(),Value::Int(count));
 let(candidate,accepted)=transition(&program,&state,action).map_err(|_|Failure::Rejected)?;
 if !accepted{return Err(Failure::Rejected)}
 let Some(Value::Int(next))=candidate.get("count")else{return Err(Failure::Configuration)};
 Ok((write_body(id,gen,object,cap,*next),*next))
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
 let mut b=Vec::new();f.take(100).read_to_end(&mut b).map_err(|_|Failure::Journal)?;
 if b.len()!=99||!b.starts_with(b"SDR1\x03")||b[45]!=1||b[86]!=2||b[87..91]!=[0,0,0,8]{return Err(Failure::Journal)}
 let generation=number(&b[37..45])?;let obj=number(&b[46..54])?;
 if generation>i64::MAX as u64||obj==0||obj>i64::MAX as u64{return Err(Failure::Journal)}
 let value=i64::from_be_bytes(b[91..99].try_into().map_err(|_|Failure::Journal)?);
 if i32::try_from(value).is_err()||value<0{return Err(Failure::Journal)}
 // Durability before any send, including recovery of a complete pre-sync frame.
 let check=OpenOptions::new().read(true).custom_flags(0x20000|0x800).open(path.join("pending.bin")).map_err(|_|Failure::Journal)?;
 check.sync_all().and_then(|_|dir.sync_all()).map_err(|_|Failure::Journal)?;Ok(b)
}
fn marker(s:&str)->Res<()>{
 println!("{s}");std::io::stdout().flush().map_err(|_|Failure::Unknown)?;
 // Test failpoint; parent sends SIGKILL. EOF or input is not permission to proceed.
 let mut line=String::new();let _=std::io::stdin().read_line(&mut line);
 Err(Failure::Unknown)
}
fn run()->Res<()>{
 let a:Vec<String>=std::env::args_os().map(|x|x.into_string().map_err(|_|Failure::Configuration)).collect::<Res<_>>()?;
 if a.len()<4{return Err(Failure::Configuration)}
 let mode=a[3].as_str();let path=Path::new(&a[2]);let dir=directory(path)?;
 let body=if mode=="recover"{
  if a.len()!=4{return Err(Failure::Configuration)}load(path,&dir)?
 }else{
  if a.len()!=6||!matches!(mode,"start"|"test-before"|"test-after"){return Err(Failure::Configuration)}
  // Fail before any new evaluation if a slot exists, including a corrupt one.
  match fs::symlink_metadata(path.join("pending.bin")){Ok(_)=>return Err(Failure::PendingExists),Err(e) if e.kind()==std::io::ErrorKind::NotFound=>{},Err(_)=>return Err(Failure::Journal)}
  let object=a[4].parse::<u64>().map_err(|_|Failure::Configuration)?;
  if object==0||object>i64::MAX as u64{return Err(Failure::Configuration)}
  // Exactly two newline-terminated 64-hex lines. Bounded read, leaves stdin
  // open for controlled test pauses. Never print the token or frame.
  let mut input=[0u8;130];std::io::stdin().read_exact(&mut input).map_err(|_|Failure::Configuration)?;
  if input[64]!=b'\n'||input[129]!=b'\n'{return Err(Failure::Configuration)}
  let cap=hex(std::str::from_utf8(&input[..64]).map_err(|_|Failure::Configuration)?)?;
  let id=hex(std::str::from_utf8(&input[65..129]).map_err(|_|Failure::Configuration)?)?;
  let (body,_)=prepare(&a[1],&cap,object,&id,&a[5])?;
  pending(path,&dir,&body)?;
  if mode=="test-before"{marker("DURABLE_PENDING")?;}
  body
 };
 let g=commit(&a[1],&body)?;
 let expected=number(&body[37..45])?.checked_add(1).ok_or(Failure::Unknown)?;
 if g!=expected{return Err(Failure::Unknown)}
 if mode=="test-after"{marker("SERVER_CONFIRMED")?;}
 let value=i64::from_be_bytes(body[91..99].try_into().map_err(|_|Failure::Journal)?);
 // Slot deliberately retained after success. A new logical operation needs
 // a fresh slot and unique request ID. No automatic GC or secret deletion.
 println!("COMMITTED|{g}|{value}");Ok(())
}
fn main(){if let Err(e)=run(){eprintln!("{e:?}");std::process::exit(1)}}
#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn native_semantics(){let p=parse(SOURCE).unwrap();assert_eq!(sedrava_core::run_tests(&p).unwrap(),2);assert!(!transition(&p,&p.states,"decrement").unwrap().1);}
 #[test]fn strict_read(){let mut b=vec![1];b.extend(1u64.to_be_bytes());b.push(2);b.extend(8u32.to_be_bytes());b.extend(i64::from(i32::MIN).to_be_bytes());assert_eq!(decode_read(&b),Ok((1,i32::MIN)));for n in 0..b.len(){assert!(decode_read(&b[..n]).is_err())}b[14..].copy_from_slice(&i64::MAX.to_be_bytes());assert_eq!(decode_read(&b),Err(Failure::Configuration));}
 #[test]fn exact_frame(){let b=write_body(&[1;32],7,2,&[3;32],-1);assert_eq!(b.len(),99);assert_eq!(&b[91..],&(-1i64).to_be_bytes());}
}
