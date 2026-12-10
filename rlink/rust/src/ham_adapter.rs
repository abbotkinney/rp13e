//! Optional ham/KISS adapter policy. Ham and private encrypted community domains never bridge.
use crate::venice::{ham::{self,Domain,IdTimer,Kind},kiss};
#[derive(Debug,Clone,PartialEq,Eq)]pub enum HamAdapterError{NotAuthorized,MissingCallsign,IdentificationDue,Codec}
pub struct HamKissAdapter{callsign:String,authorized:bool,timer:IdTimer,max_payload:usize}
impl HamKissAdapter{
 pub fn new(callsign:&str,authorized:bool,max_payload:usize)->Result<Self,ham::HamError>{Ok(Self{callsign:ham::normalize_callsign(callsign)?,authorized,timer:IdTimer::default_us(),max_payload})}
 pub fn send_text(&mut self,text:&[u8],now_s:u64)->Result<Vec<Vec<u8>>,HamAdapterError>{
  if !self.authorized{return Err(HamAdapterError::NotAuthorized)}
  if self.timer.id_due(now_s){let id=ham::encode(&self.callsign,Kind::Id,&[],self.max_payload).map_err(|_|HamAdapterError::Codec)?;let ui=kiss::Ui{dest:kiss::Addr::parse(kiss::TOCALL).map_err(|_|HamAdapterError::Codec)?,src:kiss::Addr::parse_station(&self.callsign).map_err(|_|HamAdapterError::Codec)?,path:vec![],info:id};let id_frame=kiss::frame(&kiss::encode_ui(&ui).map_err(|_|HamAdapterError::Codec)?);let payload=ham::encode(&self.callsign,Kind::Text,text,self.max_payload).map_err(|_|HamAdapterError::Codec)?;let ui=kiss::Ui{dest:kiss::Addr::parse(kiss::TOCALL).map_err(|_|HamAdapterError::Codec)?,src:kiss::Addr::parse_station(&self.callsign).map_err(|_|HamAdapterError::Codec)?,path:vec![],info:payload};self.timer.note_sent(now_s);return Ok(vec![id_frame,kiss::frame(&kiss::encode_ui(&ui).map_err(|_|HamAdapterError::Codec)?)])}
  let payload=ham::encode(&self.callsign,Kind::Text,text,self.max_payload).map_err(|_|HamAdapterError::Codec)?;
  let ui=kiss::Ui{dest:kiss::Addr::parse(kiss::TOCALL).map_err(|_|HamAdapterError::Codec)?,src:kiss::Addr::parse_station(&self.callsign).map_err(|_|HamAdapterError::Codec)?,path:vec![],info:payload};
  self.timer.note_sent(now_s);Ok(vec![kiss::frame(&kiss::encode_ui(&ui).map_err(|_|HamAdapterError::Codec)?)])
 }
 pub fn bridge_allowed(from:Domain,to:Domain)->bool{ham::bridge_allowed(from,to)}
}

#[cfg(test)]mod tests{use super::*;#[test]fn ham_and_encrypted_domains_never_bridge(){assert!(!HamKissAdapter::bridge_allowed(Domain::Ham,Domain::Encrypted));assert!(HamKissAdapter::bridge_allowed(Domain::Ham,Domain::Ham));}
#[test]fn transmit_requires_operator_authorization(){let mut a=HamKissAdapter::new("KJ6ABC",false,200).unwrap();assert_eq!(a.send_text(b"hello",1),Err(HamAdapterError::NotAuthorized));}
#[test]fn first_text_batch_includes_callsign_identification(){let mut a=HamKissAdapter::new("KJ6ABC",true,200).unwrap();let frames=a.send_text(b"hello",100).unwrap();assert_eq!(frames.len(),2);}}
