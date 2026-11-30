//! Actual pinned Sedrava DocumentStore over v6 SDR1 research broker.
//! Local synthetic fixture only. No raw bearer in argv or output.
use sedrava_core::{document::Document,document_store::{self as ds,DocumentStore,Prepared,Snapshot,ObjectValue,CommitOutcome as O},Value,Error,Result};
use std::{io::{Read,Write},os::unix::net::UnixStream,time::Duration};
struct Cap([u8;32]);
struct Client{socket:String,doc:u64}
fn err(s:&str)->Error{Error(s.into())}
fn id(s:&str)->Result<u64>{let n=s.parse::<u64>().map_err(|_|err("id"))?;if n==0||n>i64::MAX as u64||n.to_string()!=s{return Err(err("id"))}Ok(n)}
fn unhex(s:&str)->Result<[u8;32]>{if s.len()!=64||!s.bytes().all(|b|b.is_ascii_hexdigit()){return Err(err("hex"))}let mut b=[0;32];for i in 0..32{b[i]=u8::from_str_radix(&s[i*2..i*2+2],16).map_err(|_|err("hex"))?;}Ok(b)}
fn value(b:&mut Vec<u8>,v:&[u8])->Result<()>{if v.len()>65536{return Err(err("length"))}b.extend((v.len() as u32).to_be_bytes());b.extend(v);Ok(())}
fn base(op:u8,doc:u64,cap:&Cap)->Vec<u8>{let mut b=b"SDR1".to_vec();b.push(op);b.extend(doc.to_be_bytes());b.extend(cap.0);b}
struct Cursor<'a>{b:&'a[u8],i:usize}
impl<'a> Cursor<'a>{
 fn take(&mut self,n:usize)->Result<&'a[u8]>{let end=self.i.checked_add(n).ok_or_else(||err("length"))?;let r=self.b.get(self.i..end).ok_or_else(||err("truncated"))?;self.i=end;Ok(r)}
 fn u8(&mut self)->Result<u8>{Ok(self.take(1)?[0])}
 fn u64(&mut self)->Result<u64>{Ok(u64::from_be_bytes(self.take(8)?.try_into().map_err(|_|err("number"))?))}
 fn value(&mut self)->Result<Vec<u8>>{let n=u32::from_be_bytes(self.take(4)?.try_into().map_err(|_|err("length"))?) as usize;if n>65536{return Err(err("bound"))}Ok(self.take(n)?.to_vec())}
 fn done(&self)->Result<()>{if self.i==self.b.len(){Ok(())}else{Err(err("trailing"))}}
}
impl Client{
 fn exchange(&self,b:&[u8])->Result<(u8,Vec<u8>)>{
  let mut s=UnixStream::connect(&self.socket).map_err(|_|err("connect"))?;s.set_read_timeout(Some(Duration::from_secs(30))).map_err(|_|err("timeout"))?;s.set_write_timeout(Some(Duration::from_secs(10))).map_err(|_|err("timeout"))?;
  s.write_all(&(b.len() as u32).to_be_bytes()).and_then(|_|s.write_all(b)).map_err(|_|err("write"))?;
  let mut h=[0;5];s.read_exact(&mut h).map_err(|_|err("read"))?;
  let n=u32::from_be_bytes(h[1..].try_into().unwrap()) as usize;if n>4_300_000{return Err(err("bound"))}
  let mut v=vec![0;n];s.read_exact(&mut v).map_err(|_|err("read"))?;Ok((h[0],v))
 }
 fn get(&self,cap:&Cap,root:Option<u64>)->Result<Snapshot>{
  let mut b=base(if root.is_some(){8}else{5},self.doc,cap);if let Some(r)=root{b.extend(r.to_be_bytes())}
  let (status,v)=self.exchange(&b)?;if status!=0{return Err(err("not confirmed"))}
  let mut c=Cursor{b:&v,i:0};if c.u8()?!=4{return Err(err("tag"))}let generation=c.u64()?;let version=c.u64()?;let bytes=c.value()?;let n=c.u8()? as usize;if n>31{return Err(err("bound"))}
  let mut segments=Vec::new();for _ in 0..n{segments.push(ObjectValue{id:c.u64()?.to_string(),version:1,bytes:c.value()?});}c.done()?;
  let snap=Snapshot{generation,manifest:ObjectValue{id:self.doc.to_string(),version,bytes},segments};ds::restore(&snap)?;Ok(snap)
 }
 fn encoded(&self,cap:&Cap,p:&Prepared)->Result<Vec<u8>>{
  p.validate()?;if id(&p.manifest_id)?!=self.doc{return Err(err("scope"))}
  let mut b=base(6,self.doc,cap);b.extend(unhex(&p.request_id)?);b.extend(p.expected_generation.to_be_bytes());let m=p.writes.last().ok_or_else(||err("manifest"))?;b.extend(m.expected_version.unwrap_or(0).to_be_bytes());b.push((p.writes.len()-1) as u8);
  for x in &p.writes[..p.writes.len()-1]{b.extend(id(&x.id)?.to_be_bytes());value(&mut b,&x.bytes)?;}value(&mut b,&m.bytes)?;Ok(b)
 }
 fn outcome(&self,b:&[u8])->O{
  match self.exchange(b){
   Ok((0,v)) if v.len()==17&&v[0]==5=>O::Committed{generation:u64::from_be_bytes(v[1..9].try_into().unwrap()),manifest_version:u64::from_be_bytes(v[9..17].try_into().unwrap())},
   Ok((4,v)) if v.is_empty()=>O::Conflict,
   Ok((1,v)) if v.is_empty()=>O::Rejected,
   _=>O::Unknown
  }
 }
}
impl DocumentStore for Client{
 type Capability=Cap;
 fn snapshot(&mut self,cap:&Cap,doc:&str)->Result<Snapshot>{if id(doc)?!=self.doc{return Err(err("scope"))}self.get(cap,None)}
 fn commit(&mut self,cap:&Cap,p:&Prepared)->O{match self.encoded(cap,p){Ok(b)=>self.outcome(&b),Err(_)=>O::Rejected}}
 fn receipt(&mut self,cap:&Cap,request:&str)->O{let Ok(r)=unhex(request)else{return O::Rejected};let mut b=base(7,self.doc,cap);b.extend(r);self.outcome(&b)}
}
fn main(){
 let a:Vec<_>=std::env::args().collect();assert_eq!(a.len(),3);let mut key=String::new();std::io::stdin().read_line(&mut key).unwrap();let cap=Cap(unhex(key.trim()).unwrap());let mut c=Client{socket:a[1].clone(),doc:id(&a[2]).unwrap()};
 let unit="Русский English 漢字 العربية 👩‍👩‍👦 е\u{301}\r\n\n";
 let input=Document::new(&(unit.repeat(1024*1024/unit.len()+1)+"MARKER\n")).unwrap();
 let p=sedrava_core::parse(include_str!("ldoc_writer.sdr")).unwrap();let mut state=p.states.clone();state.insert("body".into(),Value::Document(input));
 for action in ["add_heading","replace_marker"]{let(next,ok)=sedrava_core::transition(&p,&state,action).unwrap();assert!(ok);state=next;}
 let Value::Document(d)=state.get("body").unwrap()else{panic!("type")};
 let ids=(0..ds::segment_count(d).unwrap()).map(|i|(1000+i).to_string()).collect::<Vec<_>>();let request="11".repeat(32);let doc=c.doc.to_string();let prep=ds::prepare(d,&doc,None,0,&request,&ids).unwrap();
 let o=c.commit(&cap,&prep);let O::Committed{generation:1,manifest_version:v}=o else{panic!("not committed {o:?}")};
 assert_eq!(c.receipt(&cap,&request),o);assert_eq!(c.commit(&cap,&prep),o);
 let snap=c.snapshot(&cap,&doc).unwrap();assert_eq!(snap.generation,1);assert_eq!(snap.manifest.version,v);assert_eq!(ds::restore(&snap).unwrap(),*d);
 println!("NATIVE_PASS bytes={} segments={} generation=1 version={v}",d.bytes(),ids.len());
}
