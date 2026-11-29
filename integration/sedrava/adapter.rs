//! Research vertical slice: actual Sedrava runtime, one int state bound by trusted host.
#![forbid(unsafe_code)]
use sedrava_core::{parse,transition,Value};
use std::{io::{Read,Write},os::unix::net::UnixStream,time::Duration};
const SOURCE:&str=include_str!("counter.sdr");
type Handle=[u8;32];
#[derive(Debug,PartialEq,Eq)]
enum Failure{Invalid,Unsupported,NotConfirmed,Unknown,Rejected,Configuration}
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
fn run()->Res<()>{
 let a:Vec<_>=std::env::args().collect();
 if a.len()!=5||!matches!(a[4].as_str(),"once"|"repeat"){return Err(Failure::Configuration)}
 let object=a[2].parse::<u64>().map_err(|_|Failure::Configuration)?;
 if object==0||object>i64::MAX as u64{return Err(Failure::Configuration)}
 let mut input=String::new();std::io::stdin().take(141).read_to_string(&mut input).map_err(|_|Failure::Configuration)?;
 if input.len()>140{return Err(Failure::Configuration)}
 let mut lines=input.lines();let cap=hex(lines.next().ok_or(Failure::Configuration)?)?;let id=hex(lines.next().ok_or(Failure::Configuration)?)?;if lines.next().is_some(){return Err(Failure::Configuration)}
 let(body,value)=prepare(&a[1],&cap,object,&id,&a[3])?;
 let g=commit(&a[1],&body)?;
 if a[4]=="repeat"{if commit(&a[1],&body)?!=g{return Err(Failure::Unknown)}}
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
