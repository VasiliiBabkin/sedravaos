//! Experimental single-guest Linux broker, not a general sandbox.
use std::{fs,io::{Read,Write},os::{fd::AsRawFd,unix::{fs::{MetadataExt,PermissionsExt},net::{UnixListener,UnixStream}}},path::Path,time::{Duration,Instant}};
use std::ffi::{c_int,c_void};
use crate::{Res,guest_dispatch};
#[repr(C)] struct Ucred{pid:i32,uid:u32,gid:u32}
extern "C"{
    fn geteuid()->u32;
    fn getsockopt(fd:c_int,level:c_int,opt:c_int,val:*mut c_void,len:*mut u32)->c_int;
}
const MAX:usize=4_300_000;
const TIME:Duration=Duration::from_secs(2);
// Research-only serialization of dispatch for operations other than document snapshots.
// External trusted CLI remains coordinated by SQLite, not this process-local lock.
#[cfg(broker_writer_fixture)]
static WRITER:std::sync::Mutex<()>=std::sync::Mutex::new(());
fn dispatch(db:&str,body:&[u8],observe:bool)->(u8,Vec<u8>){
    #[cfg(vnext_fixture)]
    if !observe{return crate::vnext::dispatch(db,body)}

    #[cfg(broker_writer_fixture)]
    let _writer=if !observe && !(body.starts_with(b"SDR1") && matches!(body.get(4),Some(5|8))){
        match WRITER.lock(){Ok(g)=>Some(g),Err(_)=>return (3,vec![])}
    }else{None};
    if observe{crate::abi::observe(db,body)}else if body.starts_with(b"SDR"){crate::abi::dispatch(db,body)}else{match guest_dispatch(db,body){Ok(v)=>(0u8,v.into_bytes()),Err(_)=>(1,b"request denied".to_vec())}}
}
fn uid()->u32{unsafe{geteuid()}} // SAFETY: no pointer arguments.
fn peer(s:&UnixStream)->Res<u32>{
    let mut cred=Ucred{pid:0,uid:0,gid:0};
    let mut len=std::mem::size_of::<Ucred>() as u32;
    // SAFETY: live socket fd, writable struct and socklen_t; Linux SO_PEERCRED.
    let rc=unsafe{getsockopt(s.as_raw_fd(),1,17,(&mut cred as *mut Ucred).cast(),&mut len)};
    if rc!=0||len as usize!=std::mem::size_of::<Ucred>(){return Err("peer credentials unavailable".into())}
    Ok(cred.uid)
}
fn read_deadline(s:&mut UnixStream,mut buf:&mut[u8],deadline:Instant)->Res<()>{
    while !buf.is_empty(){
        let remaining=deadline.checked_duration_since(Instant::now()).ok_or("request deadline")?;
        if remaining.is_zero(){return Err("request deadline".into())}
        s.set_read_timeout(Some(remaining)).map_err(|_|"read timeout setup")?;
        let n=s.read(buf).map_err(|_|"request read failed")?;
        if n==0{return Err("truncated request".into())}
        buf=&mut buf[n..];
    }Ok(())
}
// A single absolute response budget, including partial socket writes.
fn write_deadline(s:&mut UnixStream,mut buf:&[u8],deadline:Instant)->Res<()>{
    while !buf.is_empty(){
        let remaining=deadline.checked_duration_since(Instant::now()).ok_or("response deadline")?;
        if remaining.is_zero(){return Err("response deadline".into())}
        s.set_write_timeout(Some(remaining)).map_err(|_|"write timeout setup")?;
        let n=s.write(buf).map_err(|_|"response failed")?;
        if n==0{return Err("response closed".into())}
        buf=&buf[n..];
    }Ok(())
}
fn one(s:&mut UnixStream,db:&str,guest:u32,observe:bool,accepted:Instant)->Res<()>{
    #[cfg(document_profile_fixture)] let stamp=Instant::now();
    if peer(s)?!=guest{return Err("peer denied".into())}
    let deadline=accepted+TIME;
    let mut header=[0u8;4];read_deadline(s,&mut header,deadline)?;
    let len=u32::from_be_bytes(header) as usize;
    if len==0||len>MAX{return Err("frame size denied".into())}
    let mut body=vec![0;len];read_deadline(s,&mut body,deadline)?;
    #[cfg(document_profile_fixture)] let doc_profile=body.starts_with(b"SDR1") && matches!(body.get(4),Some(5..=8));
    #[cfg(document_profile_fixture)] if doc_profile { eprintln!("SR006 ingress{} {}",body[4],stamp.elapsed().as_nanos()); }
    // One frame per connection; subsequent bytes are never dispatched.
    let (status,answer)=dispatch(db,&body,observe);
    #[cfg(document_profile_fixture)] let stamp=Instant::now();
    let length=u32::try_from(answer.len()).map_err(|_|"response too large")?;
    let deadline=Instant::now()+TIME;
    let result=(||{write_deadline(s,&[status],deadline)?;write_deadline(s,&length.to_be_bytes(),deadline)?;write_deadline(s,&answer,deadline)})();
    #[cfg(document_profile_fixture)] if doc_profile { eprintln!("SR006 egress {}",stamp.elapsed().as_nanos()); }
    result
}
pub fn serve(db:&str,socket:&str,guest:u32,observe:bool)->Res<String>{
    #[cfg(vnext_fixture)]
    if observe{return Err("observer disabled in vNext fixture".into())}
    let owner=uid();
    if owner==0||guest==0||guest==owner{return Err("separate non-root identities required".into())}
    let dbpath=Path::new(db);let path=Path::new(socket);
    if !dbpath.is_absolute()||!path.is_absolute(){return Err("absolute paths required".into())}
    let meta=fs::symlink_metadata(dbpath).map_err(|_|"database unavailable")?;
    if !meta.is_file()||meta.uid()!=owner||meta.mode()&0o077!=0||meta.nlink()!=1{return Err("private database required".into())}
    let m=fs::symlink_metadata(dbpath.parent().ok_or("database parent")?).map_err(|_|"database parent unavailable")?;
    if !m.is_dir()||m.uid()!=owner||m.mode()&0o077!=0{return Err("private database directory required".into())}
    let m=fs::symlink_metadata(path.parent().ok_or("socket parent")?).map_err(|_|"socket parent unavailable")?;
    if !m.is_dir()||m.uid()!=owner||m.mode()&0o022!=0{return Err("protected socket directory required".into())}
    let listener=UnixListener::bind(path).map_err(|_|"socket bind failed")?;
    fs::set_permissions(path,fs::Permissions::from_mode(0o666)).map_err(|_|"socket permissions failed")?;
    // Sequential bounded ingress; trusted operator cleans stale socket.
    println!("READY");std::io::stdout().flush().map_err(|_|"ready output failed")?;
    #[cfg(broker_parallel_fixture)]
    if !observe{return parallel(listener,db,guest)}
    for incoming in listener.incoming(){
        let mut stream=incoming.map_err(|_|"socket accept failed")?;
        let _=one(&mut stream,db,guest,observe,Instant::now()); // no guest payloads or secrets logged
    }
    Ok(String::new())
}

// Research-only parallel ingress, four workers and eight queued connections.
// Each worker opens its own SQLite connection in the existing dispatch path.
// SQLite BEGIN IMMEDIATE still serializes storage operations. No group commit.
#[cfg(broker_parallel_fixture)]
fn parallel(listener:UnixListener,db:&str,guest:u32)->Res<String>{
    use std::sync::{Arc,Mutex,mpsc::{sync_channel,TrySendError}};
    let (tx,rx)=sync_channel::<(UnixStream,Instant)>(8);
    let rx=Arc::new(Mutex::new(rx));
    std::thread::scope(|scope|{
        for _ in 0..4{
            let rx=Arc::clone(&rx);
            scope.spawn(move||loop{
                let next=match rx.lock(){Ok(r)=>r.recv(),Err(_)=>return};
                let Ok((mut stream,accepted))=next else{return};
                let _=one(&mut stream,db,guest,false,accepted);
            });
        }
        let result=(||{
            for incoming in listener.incoming(){
                let stream=incoming.map_err(|_|"socket accept failed")?;
                let accepted=Instant::now();
                // Reject unauthorized peers before they consume a queue slot.
                if peer(&stream).ok()!=Some(guest){continue}
                match tx.try_send((stream,accepted)){
                    Ok(())|Err(TrySendError::Full(_))=>{},
                    Err(TrySendError::Disconnected(_))=>return Err("worker pool unavailable".into()),
                }
            }
            Ok(String::new())
        })();
        drop(tx);result
    })
}
