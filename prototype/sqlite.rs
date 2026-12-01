//! Minimal SQLite FFI boundary for the research prototype.
//! No guest-supplied SQL. SQLite owns callback values only during the callback.
//! Not independently audited; use a maintained binding for production review.
use std::{ffi::{c_char,c_int,c_void,CStr,CString},ptr::{self,NonNull}};
#[repr(C)] struct Sqlite{_private:[u8;0]}
#[repr(C)] struct Stmt{_private:[u8;0]}
type Callback=unsafe extern "C" fn(*mut c_void,c_int,*mut *mut c_char,*mut *mut c_char)->c_int;
#[link(name="sqlite3")]
extern "C" {
    fn sqlite3_open_v2(name:*const c_char,db:*mut *mut Sqlite,flags:c_int,vfs:*const c_char)->c_int;
    fn sqlite3_close(db:*mut Sqlite)->c_int;
    fn sqlite3_busy_timeout(db:*mut Sqlite,ms:c_int)->c_int;
    fn sqlite3_prepare_v2(db:*mut Sqlite,sql:*const c_char,n:c_int,stmt:*mut *mut Stmt,tail:*mut *const c_char)->c_int;
    fn sqlite3_finalize(stmt:*mut Stmt)->c_int;
    fn sqlite3_bind_parameter_count(stmt:*mut Stmt)->c_int;
    fn sqlite3_bind_int64(stmt:*mut Stmt,index:c_int,value:i64)->c_int;
    fn sqlite3_bind_blob(stmt:*mut Stmt,index:c_int,value:*const c_void,n:c_int,destructor:Option<unsafe extern "C" fn(*mut c_void)>)->c_int;
    fn sqlite3_step(stmt:*mut Stmt)->c_int;
    fn sqlite3_column_count(stmt:*mut Stmt)->c_int;
    fn sqlite3_column_type(stmt:*mut Stmt,index:c_int)->c_int;
    fn sqlite3_column_blob(stmt:*mut Stmt,index:c_int)->*const c_void;
    fn sqlite3_column_bytes(stmt:*mut Stmt,index:c_int)->c_int;
    fn sqlite3_exec(db:*mut Sqlite,sql:*const c_char,callback:Option<Callback>,ctx:*mut c_void,error:*mut *mut c_char)->c_int;
}
const ROW:c_int=100;
const DONE:c_int=101;
const MAX_BLOB:usize=65536;
struct Statement<'a>{raw:NonNull<Stmt>,_connection:&'a Connection}
impl Drop for Statement<'_>{fn drop(&mut self){
    // SAFETY: sole owner of a statement; connection outlives this guard.
    unsafe{sqlite3_finalize(self.raw.as_ptr());}
}}
const MAX_OUTPUT:usize=2_000_000;
pub struct Connection(NonNull<Sqlite>);
impl Connection{
    pub fn open(path:&str,create:bool)->Result<Self,String>{
        Self::open_flags(path,2 | if create{4}else{0})
    }
    #[cfg(document_snapshot_fixture)]
    pub fn open_readonly(path:&str)->Result<Self,String>{
        Self::open_flags(path,1)
    }
    fn open_flags(path:&str,mode:c_int)->Result<Self,String>{
        let name=CString::new(path).map_err(|_|"invalid DB path")?;
        let mut raw=ptr::null_mut();
        // READONLY or READWRITE, optional CREATE, NOFOLLOW; never SQLITE_OPEN_URI.
        let flags=mode | 0x01000000;
        // SAFETY: name is NUL-terminated; raw is a valid out pointer.
        let rc=unsafe{sqlite3_open_v2(name.as_ptr(),&mut raw,flags,ptr::null())};
        let db=NonNull::new(raw).map(Self).ok_or("SQLite open failed")?;
        if rc!=0{return Err("SQLite open failed".into())}
        // SAFETY: db owns a live connection.
        if unsafe{sqlite3_busy_timeout(db.0.as_ptr(),5000)}!=0{return Err("SQLite timeout setup failed".into())}
        Ok(db)
    }
    fn prepare(&self,sql:&str,count:c_int)->Result<Statement<'_>,String>{
        let sql=CString::new(sql).map_err(|_|"invalid SQL")?;
        let mut raw=ptr::null_mut();let mut tail=ptr::null();
        // SAFETY: valid connection, NUL-terminated SQL and writable out pointers.
        let rc=unsafe{sqlite3_prepare_v2(self.0.as_ptr(),sql.as_ptr(),-1,&mut raw,&mut tail)};
        let st=Statement{raw:NonNull::new(raw).ok_or("SQLite prepare failed")?,_connection:self};
        // SAFETY: tail points into still-live SQL; statement is owned by st.
        if rc!=0||tail.is_null()||unsafe{*tail}!=0||unsafe{sqlite3_bind_parameter_count(st.raw.as_ptr())}!=count{return Err("SQLite statement shape rejected".into())}
        Ok(st)
    }
    // Fixed internal INSERT, single object ID and binary payload. No guest SQL.
    pub fn insert_version_blob(&self,id:i64,bytes:&[u8])->Result<(),String>{
        if id<=0||bytes.len()>MAX_BLOB{return Err("blob bounds".into())}
        let st=self.prepare("INSERT INTO versions(object_id,payload) VALUES(?1,?2);",2)?;
        let p=st.raw.as_ptr();
        // SAFETY: SQLITE_STATIC (None): bytes remain live until st is finalized
        // in this function; even empty slices have a non-null pointer. Length bounded.
        let rc=unsafe{sqlite3_bind_int64(p,1,id)};
        if rc!=0||unsafe{sqlite3_bind_blob(p,2,bytes.as_ptr().cast(),bytes.len() as c_int,None)}!=0{return Err("SQLite blob bind failed".into())}
        if unsafe{sqlite3_step(p)}!=DONE{return Err("SQLite blob insert failed".into())}
        Ok(())
    }
    // One row, one BLOB, no coercion from TEXT/NULL; copy before next step.
    pub fn read_blob(&self,sql:&str,ids:&[i64])->Result<Vec<u8>,String>{
        if ids.len()>4||ids.iter().any(|&id|id<=0){return Err("blob IDs".into())}
        let st=self.prepare(sql,ids.len() as c_int)?;let p=st.raw.as_ptr();
        for (i,&id) in ids.iter().enumerate(){
            // SAFETY: live statement, bounded parameter index.
            if unsafe{sqlite3_bind_int64(p,(i+1) as c_int,id)}!=0{return Err("SQLite ID bind failed".into())}
        }
        // SAFETY: live statement, one row and one BLOB column required before access.
        if unsafe{sqlite3_column_count(p)}!=1||unsafe{sqlite3_step(p)}!=ROW||unsafe{sqlite3_column_type(p,0)}!=4{return Err("SQLite blob row missing or wrong type".into())}
        let data=unsafe{sqlite3_column_blob(p,0)};
        let n=unsafe{sqlite3_column_bytes(p,0)};
        if n<0||n as usize>MAX_BLOB||(n>0&&data.is_null()){return Err("SQLite blob bounds".into())}
        // SAFETY: SQLite owns bytes until next step/finalize; copied immediately.
        let out=if n==0{Vec::new()}else{unsafe{std::slice::from_raw_parts(data.cast::<u8>(),n as usize)}.to_vec()};
        if unsafe{sqlite3_step(p)}!=DONE{return Err("SQLite expected exactly one blob row".into())}
        Ok(out)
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
    // SAFETY: sole owner; statement guards borrow the connection and finalize before close.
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

#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn blob_roundtrip_and_bounds(){
  let c=Connection::open(":memory:",true).unwrap();
  c.exec("CREATE TABLE versions(id INTEGER PRIMARY KEY,object_id INTEGER,payload BLOB);").unwrap();
  let bytes:Vec<u8>=(0..=255).cycle().take(65536).collect();
  c.insert_version_blob(1,&bytes).unwrap();c.insert_version_blob(2,b"").unwrap();
  let q="SELECT payload FROM versions WHERE object_id=?1;";
  assert_eq!(c.read_blob(q,&[1]).unwrap(),bytes);assert_eq!(c.read_blob(q,&[2]).unwrap(),b"");
  assert!(c.insert_version_blob(3,&[0;65537]).is_err());assert!(c.insert_version_blob(0,b"x").is_err());
  assert!(c.read_blob(q,&[3]).is_err());assert!(c.read_blob(q,&[]).is_err());
  c.exec("INSERT INTO versions(object_id,payload) VALUES(3,'text'),(4,NULL),(5,zeroblob(65537));").unwrap();
  for id in [3,4,5]{assert!(c.read_blob(q,&[id]).is_err());}
  c.insert_version_blob(1,b"second").unwrap();assert!(c.read_blob(q,&[1]).is_err());
  assert!(c.read_blob("SELECT payload FROM versions WHERE object_id=?1; SELECT 1;",&[2]).is_err());
  assert!(c.read_blob("SELECT payload,id FROM versions WHERE object_id=?1;",&[2]).is_err());
  c.exec("BEGIN;").unwrap();c.insert_version_blob(6,b"rollback").unwrap();c.exec("ROLLBACK;").unwrap();
  assert!(c.read_blob(q,&[6]).is_err());
 }
}
