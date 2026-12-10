//! Concrete wrappers around the existing Venice Bridge protocol state machines.
//! Platform BLE code executes returned actions; this crate does not own a BLE stack or LoRa MAC.
use crate::venice::{node_link::{Action,Config,NodeLink,State,SendError},meshcore::{McAction,McConfig,McEvent,McLink,McSendError,McState}};
use crate::venice::wire::RxPacket;

#[derive(Debug,Clone,PartialEq,Eq)]
pub enum AdapterAction { Meshtastic(Action), MeshCore(McAction) }
#[derive(Debug,Clone,PartialEq)]
pub struct NormalizedRx { pub transport:&'static str,pub source_id:String,pub destination_id:Option<String>,pub channel_id:String,pub payload:Vec<u8>,pub rssi_dbm:Option<i16>,pub snr_cdb:Option<i16>,pub received_at_ms:u64 }
#[derive(Debug,Clone,PartialEq,Eq)]
pub enum AdapterSendError { NotReady,TooLarge,InvalidDestination,StackRejected }

pub struct MeshtasticBleAdapter { link:NodeLink,channel_label:String }
impl MeshtasticBleAdapter {
 pub fn new(portnum:u32,channel:u32,hop_limit:u8,want_ack:bool,config_id:u32,id_seed:u32,channel_label:String)->Self{
  Self{link:NodeLink::new(Config{portnum,channel,hop_limit,want_ack,config_id},id_seed),channel_label}
 }
 pub fn connected(&mut self){self.link.connected()}
 pub fn mtu_set(&mut self){self.link.mtu_set()}
 pub fn from_radio(&mut self,bytes:&[u8]){self.link.from_radio(bytes)}
 pub fn from_num(&mut self,n:u32){self.link.from_num(n)}
 pub fn disconnected(&mut self){self.link.disconnected()}
 pub fn state(&self)->State{self.link.state()}
 pub fn next_action(&mut self)->Option<Action>{self.link.pop_action()}
 pub fn send_broadcast(&mut self,payload:&[u8])->Result<u32,AdapterSendError>{self.link.send(payload).map_err(map_meshtastic_error)}
 pub fn send_node(&mut self,node_num:u32,payload:&[u8])->Result<u32,AdapterSendError>{self.link.send_to(node_num,payload).map_err(map_meshtastic_error)}
 pub fn drain_rx(&mut self,now_ms:u64)->Vec<NormalizedRx>{
  let mut out=Vec::new();while let Some(p)=self.link.pop_rx(){out.push(normalize_meshtastic(p,&self.channel_label,now_ms));}out
 }
}
fn map_meshtastic_error(e:SendError)->AdapterSendError{match e{SendError::NotReady=>AdapterSendError::NotReady,SendError::TooLong=>AdapterSendError::TooLarge}}
fn normalize_meshtastic(p:RxPacket,channel:&str,now:u64)->NormalizedRx{NormalizedRx{transport:"meshtastic",source_id:format!("{:08x}",p.from),destination_id:Some(format!("{:08x}",p.to)),channel_id:channel.to_string(),payload:p.payload,rssi_dbm:None,snr_cdb:None,received_at_ms:now}}

pub struct MeshCoreBleAdapter { link:McLink,channel_label:String }
impl MeshCoreBleAdapter {
 pub fn new(app_name:String,channel_index:u8,channel_name:String,channel_secret:Option<[u8;16]>,data_type:u16,channel_label:String)->Result<Self,crate::venice::meshcore::McConfigError>{
  Ok(Self{link:McLink::new(McConfig{app_name,channel_idx:channel_index,channel_name,channel_secret,data_type})?,channel_label})
 }
 pub fn connected(&mut self){self.link.connected()}
 pub fn mtu_set(&mut self){self.link.mtu_set()}
 pub fn frame(&mut self,bytes:&[u8]){self.link.frame(bytes)}
 pub fn disconnected(&mut self){self.link.disconnected()}
 pub fn state(&self)->McState{self.link.state()}
 pub fn next_action(&mut self)->Option<McAction>{self.link.pop_action()}
 pub fn next_event(&mut self)->Option<McEvent>{self.link.pop_event()}
 /// MeshCore's existing channel-datagram command is flooded. This wrapper does not claim node unicast.
 pub fn send_channel(&mut self,payload:&[u8])->Result<(),AdapterSendError>{self.link.send(payload).map_err(|e|match e{McSendError::NotReady=>AdapterSendError::NotReady,McSendError::TooLong=>AdapterSendError::TooLarge})}
 pub fn take_rx(&mut self,now:u64)->Vec<NormalizedRx>{let mut out=Vec::new();while let Some(e)=self.link.pop_event(){if let McEvent::Rx(rx)=e{out.push(NormalizedRx{transport:"meshcore",source_id:"meshcore-channel".into(),destination_id:None,channel_id:format!("{}:{}",self.channel_label,rx.channel),payload:rx.payload,rssi_dbm:None,snr_cdb:Some((rx.snr_db*100.0) as i16),received_at_ms:now});}}out}
}
