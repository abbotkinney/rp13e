//! Chirp Bridge's fixed header helpers, COBS framing and subject hash.
pub mod payload;
pub mod tables;

pub struct BridgeHeader;
impl BridgeHeader { pub const SIZE: usize = 13; }

#[repr(u8)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MsgKind {
    Text=1, Pointer=2, Want=3, Blob=4, Gps=5, BlobChunk=6, Sync=7, Print=8,
    Sos=9, Wiki=10, MbTiles=11, Crypto=12, Telemetry=13, Bulletin=14,
    Tts=15, Auth=16, Game=17,
}
impl MsgKind {
    pub fn from_u8(v:u8)->Option<Self>{Some(match v{
        1=>Self::Text,2=>Self::Pointer,3=>Self::Want,4=>Self::Blob,5=>Self::Gps,
        6=>Self::BlobChunk,7=>Self::Sync,8=>Self::Print,9=>Self::Sos,10=>Self::Wiki,
        11=>Self::MbTiles,12=>Self::Crypto,13=>Self::Telemetry,14=>Self::Bulletin,
        15=>Self::Tts,16=>Self::Auth,17=>Self::Game,_=>return None})}
}
pub fn compute_subject_hash(src:u8,dst:u8,body:&[u8])->u64{
    const PRIME:u64=0x0000_0100_0000_01b3;
    let mut h=0xcbf2_9ce4_8422_2325u64;
    for b in [src,dst].into_iter().chain(body.iter().copied()){h^=u64::from(b);h=h.wrapping_mul(PRIME);}
    h
}
pub fn cobs_encode(src:&[u8],dst:&mut[u8])->Option<usize>{
    if dst.is_empty(){return None} let(mut r,mut w,mut code_index,mut code)=(0usize,1usize,0usize,1u8);
    while r<src.len(){
        if src[r]==0{*dst.get_mut(code_index)?=code;code=1;code_index=w;w=w.checked_add(1)?;}
        else{*dst.get_mut(w)?=src[r];w+=1;code=code.checked_add(1)?;if code==0xff{*dst.get_mut(code_index)?=code;code=1;code_index=w;w=w.checked_add(1)?;}}
        r+=1;
    }
    *dst.get_mut(code_index)?=code;Some(w)
}
pub fn cobs_decode(src:&[u8],dst:&mut[u8])->Option<usize>{
    let(mut r,mut w)=(0usize,0usize);
    while r<src.len(){let code=src[r];r+=1;if code==0{return None}
        let count=usize::from(code)-1;
        if r.checked_add(count)?>src.len()||w.checked_add(count)?>dst.len(){return None}
        dst[w..w+count].copy_from_slice(&src[r..r+count]);r+=count;w+=count;
        if code<0xff&&r<src.len(){*dst.get_mut(w)?=0;w+=1;}
    }Some(w)
}
#[cfg(test)] mod tests{
 use super::*;
 #[test]fn fnv_vector_is_stable(){assert_eq!(compute_subject_hash(1,3,&[]),0x082f_2507_b4e8_91dd);}
 #[test]fn cobs_round_trip(){for input in [&b""[..],&[1,2,0,3,0,0,4][..],&(1..=254).map(|v|v as u8).collect::<Vec<_>>()[..]]{let mut e=vec![0;input.len()+input.len()/254+3];let n=cobs_encode(input,&mut e).unwrap();let mut d=vec![0;e.len()];let m=cobs_decode(&e[..n],&mut d).unwrap();assert_eq!(&d[..m],input);}}
 #[test]fn game_kind_is_registered(){assert_eq!(MsgKind::from_u8(0x11),Some(MsgKind::Game));}
}
