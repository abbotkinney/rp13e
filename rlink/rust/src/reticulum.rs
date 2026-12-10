//! Reticulum/RNode adapter contract over an already-running Reticulum instance.
//! The Reticulum stack, not R-LINK, owns RNode, link routing, retransmission and ACKs.
#[derive(Debug,Clone,PartialEq,Eq)]pub struct ReticulumDelivery{pub destination_hash:String,pub next_hop:String,pub delivered:bool,pub latency_ms:u64,pub hops:u32,pub rssi_dbm:Option<i16>,pub snr_cdb:Option<i16>,pub observed_at_ms:u64}
#[derive(Debug,Clone,PartialEq,Eq)]pub struct ReticulumPacket{pub source_hash:String,pub destination_hash:String,pub aspect:String,pub payload:Vec<u8>,pub received_at_ms:u64}
#[derive(Debug,Clone,PartialEq,Eq)]pub enum ReticulumError{NotConnected,UnauthorizedDestination,TooLarge,Stack(String)}
pub trait ReticulumClient{
 fn is_connected(&self)->bool;
 fn send(&mut self,destination_hash:&str,aspect:&str,payload:&[u8])->Result<String,ReticulumError>;
 fn receive(&mut self)->Result<Vec<ReticulumPacket>,ReticulumError>;
 fn take_delivery_observations(&mut self)->Result<Vec<ReticulumDelivery>,ReticulumError>;
}
pub struct ReticulumRNodeAdapter<C:ReticulumClient>{client:C,max_payload:usize,interface_id:u32,allowlist:Vec<String>}
impl<C:ReticulumClient> ReticulumRNodeAdapter<C>{
 pub fn new(client:C,interface_id:u32,max_payload:usize,allowlist:Vec<String>)->Self{Self{client,max_payload,interface_id,allowlist}}
 pub fn interface_id(&self)->u32{self.interface_id}
 pub fn send_unicast(&mut self,destination:&str,aspect:&str,payload:&[u8])->Result<String,ReticulumError>{
  if !self.client.is_connected(){return Err(ReticulumError::NotConnected)}
  if payload.len()>self.max_payload{return Err(ReticulumError::TooLarge)}
  if !self.allowlist.iter().any(|x|x==destination){return Err(ReticulumError::UnauthorizedDestination)}
  self.client.send(destination,aspect,payload)
 }
 pub fn receive(&mut self)->Result<Vec<ReticulumPacket>,ReticulumError>{self.client.receive()}
 pub fn delivery_observations(&mut self)->Result<Vec<ReticulumDelivery>,ReticulumError>{self.client.take_delivery_observations()}
 pub fn into_inner(self)->C{self.client}
}
