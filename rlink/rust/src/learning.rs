//! Delivery-observation route learning and reverse-pointer maintenance.
//! Observations come from existing transport owners; this module never probes radios.
use std::collections::BTreeMap;
#[derive(Debug,Clone,PartialEq,Eq)]
pub struct DeliveryObservation{pub destination_id:String,pub next_hop_id:String,pub transport_id:u16,pub interface_id:u32,pub observed_at_ms:u64,pub delivered:bool,pub latency_ms:u64,pub airtime_us:u64,pub energy_mj:u64,pub hops:u32,pub rssi_dbm:Option<i16>,pub snr_cdb:Option<i16>,pub trusted_gateway:bool,pub revoked:bool}
#[derive(Debug,Clone,PartialEq,Eq)]
pub struct Backpointer{pub destination_id:String,pub next_hop_id:String,pub transport_id:u16,pub interface_id:u32,pub last_observed_at_ms:u64,pub expires_at_ms:u64,pub successes:u32,pub failures:u32,pub latency_ewma_ms:u64,pub airtime_ewma_us:u64,pub energy_ewma_mj:u64,pub hops:u32,pub rssi_dbm:Option<i16>,pub snr_cdb:Option<i16>,pub trusted:bool,pub revoked:bool}
impl Backpointer{pub fn loss_ppm(&self)->u32{let n=self.successes.saturating_add(self.failures);if n==0{return 1_000_000;}((self.failures as u64*1_000_000)/n as u64) as u32}pub fn is_eligible(&self,now:u64,max_age:u64)->bool{self.trusted&&!self.revoked&&self.expires_at_ms>now&&now.saturating_sub(self.last_observed_at_ms)<=max_age&&self.successes>0}}
#[derive(Debug,Clone,PartialEq,Eq)]pub enum LearningError{EmptyDestination,EmptyNextHop,UntrustedObservation,RevokedObservation}
#[derive(Debug,Default)]pub struct RouteLearner{entries:BTreeMap<(String,String,u16),Backpointer>,pub ttl_ms:u64}
impl RouteLearner{
 pub fn new(ttl_ms:u64)->Self{Self{entries:BTreeMap::new(),ttl_ms}}
 pub fn observe(&mut self,o:DeliveryObservation)->Result<&Backpointer,LearningError>{
  if o.destination_id.trim().is_empty(){return Err(LearningError::EmptyDestination)}if o.next_hop_id.trim().is_empty(){return Err(LearningError::EmptyNextHop)}if !o.trusted_gateway{return Err(LearningError::UntrustedObservation)}if o.revoked{return Err(LearningError::RevokedObservation)}
  let key=(o.destination_id.clone(),o.next_hop_id.clone(),o.transport_id);
  let e=self.entries.entry(key).or_insert_with(||Backpointer{destination_id:o.destination_id.clone(),next_hop_id:o.next_hop_id.clone(),transport_id:o.transport_id,interface_id:o.interface_id,last_observed_at_ms:o.observed_at_ms,expires_at_ms:o.observed_at_ms.saturating_add(self.ttl_ms),successes:0,failures:0,latency_ewma_ms:o.latency_ms,airtime_ewma_us:o.airtime_us,energy_ewma_mj:o.energy_mj,hops:o.hops,rssi_dbm:o.rssi_dbm,snr_cdb:o.snr_cdb,trusted:true,revoked:false});
  if o.delivered{e.successes=e.successes.saturating_add(1);e.latency_ewma_ms=e.latency_ewma_ms.saturating_mul(3).saturating_add(o.latency_ms)/4;e.airtime_ewma_us=e.airtime_ewma_us.saturating_mul(3).saturating_add(o.airtime_us)/4;e.energy_ewma_mj=e.energy_ewma_mj.saturating_mul(3).saturating_add(o.energy_mj)/4;e.hops=o.hops;e.rssi_dbm=o.rssi_dbm.or(e.rssi_dbm);e.snr_cdb=o.snr_cdb.or(e.snr_cdb)}else{e.failures=e.failures.saturating_add(1)}
  e.interface_id=o.interface_id;e.last_observed_at_ms=o.observed_at_ms;e.expires_at_ms=o.observed_at_ms.saturating_add(self.ttl_ms);Ok(e)
 }
 pub fn get(&self,d:&str,n:&str,t:u16)->Option<&Backpointer>{self.entries.get(&(d.to_string(),n.to_string(),t))}
 pub fn candidates(&self,now:u64,max_age:u64)->Vec<&Backpointer>{self.entries.values().filter(|e|e.is_eligible(now,max_age)).collect()}
 pub fn revoke_next_hop(&mut self,n:&str){for e in self.entries.values_mut().filter(|e|e.next_hop_id==n){e.revoked=true;}}
 pub fn prune(&mut self,now:u64){self.entries.retain(|_,e|e.expires_at_ms>now&&!e.revoked);}
}
#[cfg(test)]mod tests{use super::*;fn obs(ok:bool)->DeliveryObservation{DeliveryObservation{destination_id:"dest".into(),next_hop_id:"gw-a".into(),transport_id:1,interface_id:7,observed_at_ms:1000,delivered:ok,latency_ms:120,airtime_us:40000,energy_mj:2,hops:2,rssi_dbm:Some(-91),snr_cdb:Some(700),trusted_gateway:true,revoked:false}}
#[test]fn learns_delivery_and_failure_observations(){let mut l=RouteLearner::new(60000);let mut bad=obs(true);bad.trusted_gateway=false;assert_eq!(l.observe(bad).unwrap_err(),LearningError::UntrustedObservation);l.observe(obs(true)).unwrap();l.observe(obs(false)).unwrap();let b=l.get("dest","gw-a",1).unwrap();assert_eq!(b.successes,1);assert_eq!(b.failures,1);assert_eq!(b.loss_ppm(),500000);assert!(b.is_eligible(1001,60000));}
#[test]fn revoked_hop_is_not_eligible(){let mut l=RouteLearner::new(100);l.observe(obs(true)).unwrap();l.revoke_next_hop("gw-a");assert!(l.candidates(1001,100).is_empty());}}
