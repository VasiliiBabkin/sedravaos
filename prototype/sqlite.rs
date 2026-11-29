//! Minimal SQLite FFI boundary for the research prototype.
//! No guest-supplied SQL. SQLite owns callback values only during the callback.
//! Not independently audited; use a maintained binding for production review.
use std::{ffi::{c_char,c_int,c_void,CStr,CString},ptr::{self,NonNull}};
#[repr(C)] struct Sqlite{_private:[u8;0]}
type Callback=unsafe extern "C" fn(*mut c_void,c_int,*mut *mut c_char,*mut *mut c_char)->c_int;
#[link(name="sqlite3")]
extern "C" {
    fn sqlite3_open_v2(name:*const c_char,db:*mut *mut Sqlite,flags:c_int,vfs:*const c_char)->c_int;
    fn sqlite3_close(db:*mut Sqlite)->c_int;
    fn sqlite3_busy_timeout(db:*mut Sqlite,ms:c_int)->c_int;
    fn sqlite3_exec(db:*mut Sqlite,sql:*const c_char,callback:Option<Callback>,ctx:*mut c_void,error:*mut *mut c_char)->c_int;
}
const MAX_OUTPUT:usize=2_000_000;
pub struct Connection(NonNull<Sqlite>);
impl Connection{
    pub fn open(path:&str,create:bool)->Result<Self,String>{
        let name=CString::new(path).map_err(|_|"invalid DB path")?;
        let mut raw=ptr::null_mut();
        // READWRITE | (CREATE when init) | NOFOLLOW; never SQLITE_OPEN_URI.
        let flags=2 | if create{4}else{0} | 0x01000000;
        // SAFETY: name is NUL-terminated; raw is a valid out pointer.
        let rc=unsafe{sqlite3_open_v2(name.as_ptr(),&mut raw,flags,ptr::null())};
        let db=NonNull::new(raw).map(Self).ok_or("SQLite open failed")?;
        if rc!=0{return Err("SQLite open failed".into())}
        // SAFETY: db owns a live connection.
        if unsafe{sqlite3_busy_timeout(db.0.as_ptr(),5000)}!=0{return Err("SQLite timeout setup failed".into())}
        Ok(db)
    }
    pub fn exec(&self,sql:&str)->Result<String,String>{
        let sql=CString::new(sql).map_err(|_|"invalid SQL")?;
        let mut out=Vec::<u8>::new();
        // SAFETY: connection and SQL live until sqlite3_exec returns; SQLite
        // invokes the callback synchronously with this exclusive output buffer.
        let rc=unsafe{sqlite3_exec(self.0.as_ptr(),sql.as_ptr(),Some(row),(&mut out as *mut Vec<u8>).cast(),ptr::null_mut())};
        if rc!=0{return Err("SQLite rejected operation (constraint, conflict or I/O failure)".into())}
        String::from_utf8(out).map_err(|_|"invalid SQLite output".into())
    }
}
impl Drop for Connection{fn drop(&mut self){
    // SAFETY: sole owner; sqlite3_exec finalizes all statements before returning.
    unsafe{sqlite3_close(self.0.as_ptr());}
}}
unsafe extern "C" fn row(ctx:*mut c_void,n:c_int,values:*mut *mut c_char,_names:*mut *mut c_char)->c_int{
    // SAFETY: SQLite's exec callback contract supplies n pointers, each null
    // or a NUL-terminated string valid until this callback returns. ctx is
    // the Vec<u8> exclusively borrowed by the synchronous caller.
    if ctx.is_null()||n<0||n>128||values.is_null(){return 1}
    let result=std::panic::catch_unwind(std::panic::AssertUnwindSafe(||{
        let out=unsafe{&mut *ctx.cast::<Vec<u8>>()};
        for i in 0..n as usize{
            let p=unsafe{*values.add(i)};
            let b=if p.is_null(){&[][..]}else{unsafe{CStr::from_ptr(p)}.to_bytes()};
            if b.len()>MAX_OUTPUT.saturating_sub(out.len()).saturating_sub(2){return false}
            if i!=0{out.push(b'|')}out.extend_from_slice(b);
        }
        if out.len()>=MAX_OUTPUT{return false}out.push(b'\n');true
    }));
    if matches!(result,Ok(true)){0}else{1}
}
