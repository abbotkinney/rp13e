//! Canonical wire encodings for contribution-evidence and adapter-profile records.
//! These encodings preserve data only; they do not authenticate issuers,
//! prove delivery, grant authority, or mint service credits.

use super::{validate_evidence, AdapterProfileV1, ContributionEvidence, EvidenceLevel, Id};

pub const ADAPTER_PROFILE_SCHEMA_VERSION: u16 = 1;
pub const CONTRIBUTION_EVIDENCE_SCHEMA_VERSION: u16 = 1;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum EvidenceAdapterWireError {
    BadMagic,
    Truncated,
    LengthMismatch,
    UnsupportedVersion,
    InvalidFlags,
    InvalidEnum,
    InvalidRecord,
}

fn push_u16(out:&mut Vec<u8>,v:u16){out.extend_from_slice(&v.to_be_bytes());}
fn push_u32(out:&mut Vec<u8>,v:u32){out.extend_from_slice(&v.to_be_bytes());}
fn push_u64(out:&mut Vec<u8>,v:u64){out.extend_from_slice(&v.to_be_bytes());}

struct Reader<'a>{bytes:&'a [u8],offset:usize}
impl<'a> Reader<'a>{
    fn take(&mut self,n:usize)->Result<&'a [u8],EvidenceAdapterWireError>{
        let end=self.offset.checked_add(n).ok_or(EvidenceAdapterWireError::LengthMismatch)?;
        if end>self.bytes.len(){return Err(EvidenceAdapterWireError::Truncated);}
        let out=&self.bytes[self.offset..end]; self.offset=end; Ok(out)
    }
    fn u8(&mut self)->Result<u8,EvidenceAdapterWireError>{Ok(self.take(1)?[0])}
    fn u16(&mut self)->Result<u16,EvidenceAdapterWireError>{Ok(u16::from_be_bytes(self.take(2)?.try_into().map_err(|_|EvidenceAdapterWireError::Truncated)?))}
    fn u32(&mut self)->Result<u32,EvidenceAdapterWireError>{Ok(u32::from_be_bytes(self.take(4)?.try_into().map_err(|_|EvidenceAdapterWireError::Truncated)?))}
    fn u64(&mut self)->Result<u64,EvidenceAdapterWireError>{Ok(u64::from_be_bytes(self.take(8)?.try_into().map_err(|_|EvidenceAdapterWireError::Truncated)?))}
    fn id(&mut self)->Result<Id,EvidenceAdapterWireError>{let mut b=[0;16];b.copy_from_slice(self.take(16)?);Ok(Id(b))}
}

fn evidence_level_to_byte(level:EvidenceLevel)->u8{
    match level{EvidenceLevel::SelfClaim=>1,EvidenceLevel::NeighborReceipt=>2,EvidenceLevel::MultiRelay=>3,
        EvidenceLevel::DestinationReceipt=>4,EvidenceLevel::IndependentlyVerifiable=>5}
}
fn byte_to_evidence_level(v:u8)->Result<EvidenceLevel,EvidenceAdapterWireError>{
    match v{1=>Ok(EvidenceLevel::SelfClaim),2=>Ok(EvidenceLevel::NeighborReceipt),3=>Ok(EvidenceLevel::MultiRelay),
        4=>Ok(EvidenceLevel::DestinationReceipt),5=>Ok(EvidenceLevel::IndependentlyVerifiable),
        _=>Err(EvidenceAdapterWireError::InvalidEnum)}
}

/// APF1 schema v1: fixed-size adapter capability profile.
pub fn encode_adapter_profile(value:&AdapterProfileV1)->Result<Vec<u8>,EvidenceAdapterWireError>{
    value.validate().map_err(|_|EvidenceAdapterWireError::InvalidRecord)?;
    let flags=u8::from(value.fragmentation)|(u8::from(value.reassembly)<<1)|(u8::from(value.link_ack)<<2)
        |(u8::from(value.link_retry)<<3)|(u8::from(value.duplicate_filter)<<4)|(u8::from(value.streaming)<<5);
    let mut out=Vec::with_capacity(37);
    out.extend_from_slice(b"APF1");push_u16(&mut out,ADAPTER_PROFILE_SCHEMA_VERSION);out.push(flags);
    out.extend_from_slice(&value.adapter_id.0);push_u16(&mut out,value.transport_kind);
    push_u32(&mut out,value.max_frame_bytes);push_u32(&mut out,value.max_application_payload_bytes);
    push_u32(&mut out,value.max_reassembly_bytes);
    Ok(out)
}

/// Decode exactly one APF1 profile. The profile describes adapter claims; it
/// does not attest that the adapter actually provides the described behavior.
pub fn decode_adapter_profile(bytes:&[u8])->Result<AdapterProfileV1,EvidenceAdapterWireError>{
    if bytes.len()<37{return Err(EvidenceAdapterWireError::Truncated);}
    if bytes.len()!=37{return Err(EvidenceAdapterWireError::LengthMismatch);}
    let mut r=Reader{bytes,offset:0};
    if r.take(4)?!=b"APF1"{return Err(EvidenceAdapterWireError::BadMagic);}
    if r.u16()?!=ADAPTER_PROFILE_SCHEMA_VERSION{return Err(EvidenceAdapterWireError::UnsupportedVersion);}
    let flags=r.u8()?;if flags&!0x3f!=0{return Err(EvidenceAdapterWireError::InvalidFlags);}
    let value=AdapterProfileV1{adapter_id:r.id()?,transport_kind:r.u16()?,max_frame_bytes:r.u32()?,
        max_application_payload_bytes:r.u32()?,max_reassembly_bytes:r.u32()?,
        fragmentation:flags&1!=0,reassembly:flags&2!=0,link_ack:flags&4!=0,
        link_retry:flags&8!=0,duplicate_filter:flags&16!=0,streaming:flags&32!=0};
    if r.offset!=bytes.len(){return Err(EvidenceAdapterWireError::LengthMismatch);}
    value.validate().map_err(|_|EvidenceAdapterWireError::InvalidRecord)?;
    Ok(value)
}

/// EVD1 schema v1: fixed-size contribution evidence. A receipt proves only
/// the event it describes; this format does not create a global reputation.
pub fn encode_contribution_evidence(value:&ContributionEvidence)->Result<Vec<u8>,EvidenceAdapterWireError>{
    validate_evidence(value).map_err(|_|EvidenceAdapterWireError::InvalidRecord)?;
    let mut out=Vec::with_capacity(148);
    out.extend_from_slice(b"EVD1");push_u16(&mut out,CONTRIBUTION_EVIDENCE_SCHEMA_VERSION);
    out.push(evidence_level_to_byte(value.level));out.push(0);
    out.extend_from_slice(&value.event_id.0);out.extend_from_slice(&value.task_id.0);
    out.extend_from_slice(&value.content_digest);out.extend_from_slice(&value.subject.0);
    out.extend_from_slice(&value.verifier.0);push_u32(&mut out,value.policy_version);
    push_u64(&mut out,value.observed_at_ms);out.extend_from_slice(&value.evidence_digest);
    Ok(out)
}

/// Decode exactly one EVD1 record. This is an evidence data structure, not a
/// signed receipt or an award/credit instruction.
pub fn decode_contribution_evidence(bytes:&[u8])->Result<ContributionEvidence,EvidenceAdapterWireError>{
    if bytes.len()<148{return Err(EvidenceAdapterWireError::Truncated);}
    if bytes.len()!=148{return Err(EvidenceAdapterWireError::LengthMismatch);}
    let mut r=Reader{bytes,offset:0};
    if r.take(4)?!=b"EVD1"{return Err(EvidenceAdapterWireError::BadMagic);}
    if r.u16()?!=CONTRIBUTION_EVIDENCE_SCHEMA_VERSION{return Err(EvidenceAdapterWireError::UnsupportedVersion);}
    let level=byte_to_evidence_level(r.u8()?)?;
    if r.u8()?!=0{return Err(EvidenceAdapterWireError::InvalidFlags);}
    let event_id=r.id()?;let task_id=r.id()?;
    let mut content_digest=[0;32];content_digest.copy_from_slice(r.take(32)?);
    let subject=r.id()?;let verifier=r.id()?;let policy_version=r.u32()?;let observed_at_ms=r.u64()?;
    let mut evidence_digest=[0;32];evidence_digest.copy_from_slice(r.take(32)?);
    let value=ContributionEvidence{event_id,task_id,content_digest,subject,verifier,level,policy_version,observed_at_ms,evidence_digest};
    if r.offset!=bytes.len(){return Err(EvidenceAdapterWireError::LengthMismatch);}
    validate_evidence(&value).map_err(|_|EvidenceAdapterWireError::InvalidRecord)?;
    Ok(value)
}

#[cfg(test)]
mod tests{
    use super::*;
    fn id(n:u8)->Id{let mut b=[0;16];b[15]=n;Id(b)}

    #[test]
    fn adapter_profile_codec_round_trips_and_rejects_reserved_flags(){
        let value=AdapterProfileV1{adapter_id:id(1),transport_kind:2,max_frame_bytes:256,
            max_application_payload_bytes:200,fragmentation:true,reassembly:true,max_reassembly_bytes:1024,
            link_ack:true,link_retry:false,duplicate_filter:true,streaming:false};
        let bytes=encode_adapter_profile(&value).unwrap();
        let golden="4150463100011700000000000000000000000000000001020300000100000000c800000400";
        let actual:String=bytes.iter().map(|b|format!("{${b}:02x}")).collect();
        assert_eq!(actual,golden);
        assert_eq!(decode_adapter_profile(&bytes).unwrap(),value);
        let mut bad=bytes;bad[6]=0x80;
        assert_eq!(decode_adapter_profile(&bad),Err(EvidenceAdapterWireError::InvalidFlags));
    }

    #[test]
    fn contribution_evidence_codec_round_trips_and_rejects_bad_level(){
        let value=ContributionEvidence{event_id:id(1),task_id:id(2),content_digest:[3;32],subject:id(4),
            verifier:id(5),level:EvidenceLevel::DestinationReceipt,policy_version:6,observed_at_ms:7,evidence_digest:[8;32]};
        let bytes=encode_contribution_evidence(&value).unwrap();
        assert_eq!(bytes.len(),148);
        let golden="45564431000104000000000000000000000000000000000100000000000000000000000000000002030303030303030303030303030303030303030303030303030303030303030300000000000000000000000000000004000000000000000000000000000000050000000600000000000000070808080808080808080808080808080808080808080808080808080808080808";
        let actual:String=bytes.iter().map(|b|format!("{${b}:02x}")).collect();
        assert_eq!(actual,golden);
        assert_eq!(decode_contribution_evidence(&bytes).unwrap(),value);
        let mut bad=bytes;bad[6]=0xff;
        assert_eq!(decode_contribution_evidence(&bad),Err(EvidenceAdapterWireError::InvalidEnum));
        let mut reserved=encode_contribution_evidence(&value).unwrap();reserved[7]=1;
        assert_eq!(decode_contribution_evidence(&reserved),Err(EvidenceAdapterWireError::InvalidFlags));
    }

    #[test]
    fn adapter_and_evidence_codecs_reject_trailing_bytes(){
        let profile=AdapterProfileV1{adapter_id:id(1),transport_kind:2,max_frame_bytes:256,
            max_application_payload_bytes:200,fragmentation:false,reassembly:false,max_reassembly_bytes:0,
            link_ack:false,link_retry:false,duplicate_filter:false,streaming:false};
        let mut p=encode_adapter_profile(&profile).unwrap();p.push(0);
        assert_eq!(decode_adapter_profile(&p),Err(EvidenceAdapterWireError::LengthMismatch));
        let evidence=ContributionEvidence{event_id:id(1),task_id:id(2),content_digest:[3;32],subject:id(4),
            verifier:id(5),level:EvidenceLevel::SelfClaim,policy_version:1,observed_at_ms:1,evidence_digest:[6;32]};
        let mut e=encode_contribution_evidence(&evidence).unwrap();e.push(0);
        assert_eq!(decode_contribution_evidence(&e),Err(EvidenceAdapterWireError::LengthMismatch));
    }
}
