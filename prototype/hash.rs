//! Linux OpenSSL 3 SHA-256 adapter. No custom cryptographic algorithm.
use std::ffi::c_uchar;
use crate::Res;
#[link(name="libcrypto.so.3",kind="dylib",modifiers="+verbatim")]
extern "C" {
    fn SHA256(d:*const c_uchar,n:usize,md:*mut c_uchar)->*mut c_uchar;
}
pub fn digest(bytes:&[u8])->Res<String>{
    let mut out=[0u8;32];
    // SAFETY: input valid for bytes.len(), output valid for 32 bytes,
    // non-overlapping, explicit caller-owned output (never static storage).
    let result=unsafe{SHA256(bytes.as_ptr(),bytes.len(),out.as_mut_ptr())};
    if result!=out.as_mut_ptr(){return Err("hash failed".into())}
    const HEX:&[u8;16]=b"0123456789abcdef";
    let mut hex=String::with_capacity(64);
    for b in out{hex.push(HEX[(b>>4) as usize] as char);hex.push(HEX[(b&15) as usize] as char)}
    Ok(hex)
}
#[cfg(test)]
mod tests{
    use super::*;
    use std::{io::Write,process::{Command,Stdio}};
    #[test]fn known_vectors(){
        assert_eq!(digest(b"").unwrap(),"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
        assert_eq!(digest(b"abc").unwrap(),"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
        assert_eq!(digest(&vec![b'a';1_000_000]).unwrap(),"cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0");
    }
    #[test]fn reference_comparison(){
        let mut seed=0x12345678u32;
        for n in [0,1,31,32,55,56,63,64,65,127,128,129,1024,65536,2_200_000]{
            let mut b=Vec::with_capacity(n);
            for _ in 0..n{seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;b.push(seed as u8)}
            let mut p=Command::new("/usr/bin/sha256sum").stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
            p.stdin.take().unwrap().write_all(&b).unwrap();
            let r=p.wait_with_output().unwrap();assert!(r.status.success());
            assert_eq!(digest(&b).unwrap(),std::str::from_utf8(&r.stdout).unwrap().split_whitespace().next().unwrap());
        }
    }
}
