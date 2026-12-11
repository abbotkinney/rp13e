//! Canonical binary encodings for CHIRP identity descriptors and typed reverse references.
//!
//! These records are deterministic serialization only. They are not signed,
//! authenticated, encrypted, or proof of identity/authority. The enclosing
//! session must authenticate the exact bytes and bind them to its transcript.

use super::{IdentityDescriptor, IdentityKind, Id, Relation, ReverseReference};

pub const DESCRIPTOR_SCHEMA_VERSION: u16 = 1;
pub const REFERENCE_SCHEMA_VERSION: u16 = 1;
pub const MAX_RETRIEVAL_LOCATOR_BYTES: usize = 1024;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DescriptorWireError {
    BadMagic,
    Truncated,
    LengthMismatch,
    UnsupportedVersion,
    InvalidKind,
    InvalidFlags,
    InvalidUtf8,
    LocatorTooLong,
    InvalidRecord,
    MissingContentDigest,
}

fn push_u16(out: &mut Vec<u8>, value: u16) { out.extend_from_slice(&value.to_be_bytes()); }
fn push_u32(out: &mut Vec<u8>, value: u32) { out.extend_from_slice(&value.to_be_bytes()); }
fn push_u64(out: &mut Vec<u8>, value: u64) { out.extend_from_slice(&value.to_be_bytes()); }

struct Reader<'a> { bytes: &'a [u8], offset: usize }
impl<'a> Reader<'a> {
    fn take(&mut self, len: usize) -> Result<&'a [u8], DescriptorWireError> {
        let end = self.offset.checked_add(len).ok_or(DescriptorWireError::LengthMismatch)?;
        if end > self.bytes.len() { return Err(DescriptorWireError::Truncated); }
        let value = &self.bytes[self.offset..end];
        self.offset = end;
        Ok(value)
    }
    fn u8(&mut self) -> Result<u8, DescriptorWireError> { Ok(self.take(1)?[0]) }
    fn u16(&mut self) -> Result<u16, DescriptorWireError> {
        Ok(u16::from_be_bytes(self.take(2)?.try_into().map_err(|_| DescriptorWireError::Truncated)?))
    }
    fn u32(&mut self) -> Result<u32, DescriptorWireError> {
        Ok(u32::from_be_bytes(self.take(4)?.try_into().map_err(|_| DescriptorWireError::Truncated)?))
    }
    fn u64(&mut self) -> Result<u64, DescriptorWireError> {
        Ok(u64::from_be_bytes(self.take(8)?.try_into().map_err(|_| DescriptorWireError::Truncated)?))
    }
    fn id(&mut self) -> Result<Id, DescriptorWireError> {
        let mut bytes = [0; 16];
        bytes.copy_from_slice(self.take(16)?);
        Ok(Id(bytes))
    }
}

fn identity_kind_to_byte(kind: IdentityKind) -> u8 {
    match kind {
        IdentityKind::Node => 1, IdentityKind::Device => 2, IdentityKind::Interface => 3,
        IdentityKind::Service => 4, IdentityKind::Point => 5, IdentityKind::Content => 6,
        IdentityKind::Issuer => 7,
    }
}
fn byte_to_identity_kind(value: u8) -> Result<IdentityKind, DescriptorWireError> {
    match value {
        1 => Ok(IdentityKind::Node), 2 => Ok(IdentityKind::Device),
        3 => Ok(IdentityKind::Interface), 4 => Ok(IdentityKind::Service),
        5 => Ok(IdentityKind::Point), 6 => Ok(IdentityKind::Content),
        7 => Ok(IdentityKind::Issuer), _ => Err(DescriptorWireError::InvalidKind),
    }
}

/// Encode DSC2 descriptor schema v1. The locator is bounded UTF-8 metadata,
/// never the identity of content; content descriptors require a digest.
pub fn encode_descriptor(value: &IdentityDescriptor) -> Result<Vec<u8>, DescriptorWireError> {
    if value.id.0.iter().all(|b| *b == 0) || value.subject_node.0.iter().all(|b| *b == 0)
        || value.issuer.0.iter().all(|b| *b == 0) || value.expires_at_ms <= value.issued_at_ms {
        return Err(DescriptorWireError::InvalidRecord);
    }
    if value.kind == IdentityKind::Content && value.content_digest.is_none() {
        return Err(DescriptorWireError::MissingContentDigest);
    }
    let locator = value.retrieval_locator.as_deref().unwrap_or("").as_bytes();
    if locator.len() > MAX_RETRIEVAL_LOCATOR_BYTES { return Err(DescriptorWireError::LocatorTooLong); }
    if value.retrieval_locator.as_deref() == Some("") { return Err(DescriptorWireError::InvalidRecord); }
    let flags = u8::from(value.content_digest.is_some()) | (u8::from(value.retrieval_locator.is_some()) << 1) | (u8::from(value.revoked) << 2);
    let mut out = Vec::with_capacity(78 + value.content_digest.map(|_| 32).unwrap_or(0) + locator.len());
    out.extend_from_slice(b"DSC2");
    push_u16(&mut out, DESCRIPTOR_SCHEMA_VERSION);
    out.push(identity_kind_to_byte(value.kind));
    out.push(flags);
    out.extend_from_slice(&value.id.0);
    out.extend_from_slice(&value.subject_node.0);
    out.extend_from_slice(&value.issuer.0);
    push_u32(&mut out, value.version);
    push_u64(&mut out, value.issued_at_ms);
    push_u64(&mut out, value.expires_at_ms);
    if let Some(digest) = value.content_digest { out.extend_from_slice(&digest); }
    push_u16(&mut out, locator.len() as u16);
    out.extend_from_slice(locator);
    Ok(out)
}

/// Decode exactly one DSC2 descriptor. No trailing bytes or unknown flag bits
/// are accepted. Time validity is checked by the caller against its clock.
pub fn decode_descriptor(bytes: &[u8]) -> Result<IdentityDescriptor, DescriptorWireError> {
    if bytes.len() < 78 { return Err(DescriptorWireError::Truncated); }
    let mut r = Reader { bytes, offset: 0 };
    if r.take(4)? != b"DSC2" { return Err(DescriptorWireError::BadMagic); }
    if r.u16()? != DESCRIPTOR_SCHEMA_VERSION { return Err(DescriptorWireError::UnsupportedVersion); }
    let kind = byte_to_identity_kind(r.u8()?)?;
    let flags = r.u8()?;
    if flags & !0x07 != 0 { return Err(DescriptorWireError::InvalidFlags); }
    let id = r.id()?;
    let subject_node = r.id()?;
    let issuer = r.id()?;
    let version = r.u32()?;
    let issued_at_ms = r.u64()?;
    let expires_at_ms = r.u64()?;
    let content_digest = if flags & 1 != 0 {
        let mut digest = [0; 32]; digest.copy_from_slice(r.take(32)?); Some(digest)
    } else { None };
    let locator_len = r.u16()? as usize;
    if locator_len > MAX_RETRIEVAL_LOCATOR_BYTES { return Err(DescriptorWireError::LocatorTooLong); }
    let locator_bytes = r.take(locator_len)?;
    let retrieval_locator = if flags & 2 != 0 {
        if locator_len == 0 { return Err(DescriptorWireError::InvalidRecord); }
        Some(std::str::from_utf8(locator_bytes).map_err(|_| DescriptorWireError::InvalidUtf8)?.to_owned())
    } else {
        if locator_len != 0 { return Err(DescriptorWireError::InvalidFlags); }
        None
    };
    if r.offset != bytes.len() { return Err(DescriptorWireError::LengthMismatch); }
    if kind == IdentityKind::Content && content_digest.is_none() { return Err(DescriptorWireError::MissingContentDigest); }
    let value = IdentityDescriptor { id, kind, subject_node, issuer, version, content_digest, retrieval_locator,
        issued_at_ms, expires_at_ms, revoked: flags & 4 != 0 };
    if id.0.iter().all(|b| *b == 0) || subject_node.0.iter().all(|b| *b == 0)
        || issuer.0.iter().all(|b| *b == 0) || expires_at_ms <= issued_at_ms {
        return Err(DescriptorWireError::InvalidRecord);
    }
    Ok(value)
}

fn relation_to_byte(relation: Relation) -> u8 {
    match relation {
        Relation::Parent => 1, Relation::Previous => 2, Relation::Next => 3,
        Relation::ReplyTo => 4, Relation::Callback => 5, Relation::ReturnVia => 6,
        Relation::Predecessor => 7, Relation::Successor => 8, Relation::Content => 9,
        Relation::Manifest => 10, Relation::CachedCopy => 11, Relation::Supersedes => 12,
        Relation::Revokes => 13, Relation::EvidenceFor => 14, Relation::RouteVia => 15,
        Relation::PeerOf => 16, Relation::IntroducedBy => 17,
    }
}
fn byte_to_relation(value: u8) -> Result<Relation, DescriptorWireError> {
    match value {
        1 => Ok(Relation::Parent), 2 => Ok(Relation::Previous), 3 => Ok(Relation::Next),
        4 => Ok(Relation::ReplyTo), 5 => Ok(Relation::Callback), 6 => Ok(Relation::ReturnVia),
        7 => Ok(Relation::Predecessor), 8 => Ok(Relation::Successor), 9 => Ok(Relation::Content),
        10 => Ok(Relation::Manifest), 11 => Ok(Relation::CachedCopy), 12 => Ok(Relation::Supersedes),
        13 => Ok(Relation::Revokes), 14 => Ok(Relation::EvidenceFor), 15 => Ok(Relation::RouteVia),
        16 => Ok(Relation::PeerOf), 17 => Ok(Relation::IntroducedBy), _ => Err(DescriptorWireError::InvalidKind),
    }
}

/// Encode RREF reverse-reference schema v1. IDs are fixed-width and relation
/// values are registry-defined; flags carry only the local revoked marker.
pub fn encode_reference(value: &ReverseReference) -> Result<Vec<u8>, DescriptorWireError> {
    if value.id.0.iter().all(|b| *b == 0) || value.source.0.iter().all(|b| *b == 0)
        || value.target.0.iter().all(|b| *b == 0) || value.context_id.0.iter().all(|b| *b == 0)
        || value.issuer.0.iter().all(|b| *b == 0) || value.expires_at_ms <= value.issued_at_ms {
        return Err(DescriptorWireError::InvalidRecord);
    }
    let mut out = Vec::with_capacity(108);
    out.extend_from_slice(b"RREF");
    push_u16(&mut out, REFERENCE_SCHEMA_VERSION);
    out.push(relation_to_byte(value.relation));
    out.push(u8::from(value.revoked));
    out.extend_from_slice(&value.id.0);
    out.extend_from_slice(&value.source.0);
    out.extend_from_slice(&value.target.0);
    out.extend_from_slice(&value.context_id.0);
    out.extend_from_slice(&value.issuer.0);
    push_u32(&mut out, value.dictionary_epoch);
    push_u64(&mut out, value.issued_at_ms);
    push_u64(&mut out, value.expires_at_ms);
    Ok(out)
}

/// Decode exactly one RREF record. Decoding does not insert it into a
/// registry, authenticate its issuer, or confer rights over its target.
pub fn decode_reference(bytes: &[u8]) -> Result<ReverseReference, DescriptorWireError> {
    if bytes.len() < 108 { return Err(DescriptorWireError::Truncated); }
    if bytes.len() != 108 { return Err(DescriptorWireError::LengthMismatch); }
    let mut r = Reader { bytes, offset: 0 };
    if r.take(4)? != b"RREF" { return Err(DescriptorWireError::BadMagic); }
    if r.u16()? != REFERENCE_SCHEMA_VERSION { return Err(DescriptorWireError::UnsupportedVersion); }
    let relation = byte_to_relation(r.u8()?)?;
    let flags = r.u8()?;
    if flags & !1 != 0 { return Err(DescriptorWireError::InvalidFlags); }
    let value = ReverseReference { id:r.id()?, source:r.id()?, target:r.id()?, context_id:r.id()?,
        issuer:r.id()?, dictionary_epoch:r.u32()?, issued_at_ms:r.u64()?, expires_at_ms:r.u64()?,
        relation, revoked:flags & 1 != 0 };
    if value.id.0.iter().all(|b| *b == 0) || value.source.0.iter().all(|b| *b == 0)
        || value.target.0.iter().all(|b| *b == 0) || value.context_id.0.iter().all(|b| *b == 0)
        || value.issuer.0.iter().all(|b| *b == 0) || value.expires_at_ms <= value.issued_at_ms {
        return Err(DescriptorWireError::InvalidRecord);
    }
    Ok(value)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn id(n:u8) -> Id { let mut b=[0;16]; b[15]=n; Id(b) }

    #[test]
    fn descriptor_codec_has_stable_golden_vector_and_round_trips() {
        let value = IdentityDescriptor { id:id(1), kind:IdentityKind::Content, subject_node:id(2), issuer:id(3),
            version:0x01020304, content_digest:Some([4;32]), retrieval_locator:Some("x".into()),
            issued_at_ms:10, expires_at_ms:100, revoked:false };
        let encoded = encode_descriptor(&value).unwrap();
        let golden = "445343320001060300000000000000000000000000000001000000000000000000000000000000020000000000000000000000000000000301020304000000000000000a00000000000000640404040404040404040404040404040404040404040404040404040404040404000178";
        let actual:String = encoded.iter().map(|b| format!("{b:02x}")).collect();
        assert_eq!(actual, golden);
        assert_eq!(decode_descriptor(&encoded).unwrap(), value);
        assert_eq!(encode_descriptor(&decode_descriptor(&encoded).unwrap()).unwrap(), encoded);
    }

    #[test]
    fn descriptor_codec_rejects_missing_content_digest_bad_flags_and_trailing_bytes() {
        let mut value = IdentityDescriptor { id:id(1), kind:IdentityKind::Content, subject_node:id(2), issuer:id(3),
            version:1, content_digest:None, retrieval_locator:None, issued_at_ms:1, expires_at_ms:100, revoked:false };
        assert_eq!(encode_descriptor(&value), Err(DescriptorWireError::MissingContentDigest));
        value.content_digest=Some([5;32]);
        let mut bytes=encode_descriptor(&value).unwrap();
        bytes[7]=0x80;
        assert_eq!(decode_descriptor(&bytes), Err(DescriptorWireError::InvalidFlags));
        let mut bytes=encode_descriptor(&value).unwrap(); bytes.push(0);
        assert_eq!(decode_descriptor(&bytes), Err(DescriptorWireError::LengthMismatch));
    }

    #[test]
    fn descriptor_codec_rejects_invalid_utf8_and_oversized_locator() {
        let value = IdentityDescriptor { id:id(1), kind:IdentityKind::Node, subject_node:id(2), issuer:id(3),
            version:1, content_digest:None, retrieval_locator:Some("x".into()),
            issued_at_ms:1, expires_at_ms:100, revoked:false };
        let mut bytes=encode_descriptor(&value).unwrap();
        bytes[78]=0xff;
        assert_eq!(decode_descriptor(&bytes),Err(DescriptorWireError::InvalidUtf8));
        let oversized=IdentityDescriptor { retrieval_locator:Some("x".repeat(MAX_RETRIEVAL_LOCATOR_BYTES+1)), ..value };
        assert_eq!(encode_descriptor(&oversized),Err(DescriptorWireError::LocatorTooLong));
    }

    #[test]
    fn reverse_reference_codec_has_stable_golden_vector_and_round_trips() {
        let value=ReverseReference { id:id(1), relation:Relation::IntroducedBy, source:id(2), target:id(3),
            context_id:id(4), dictionary_epoch:7, issuer:id(5), issued_at_ms:10, expires_at_ms:100, revoked:true };
        let encoded=encode_reference(&value).unwrap();
        let golden="5252454600011101000000000000000000000000000000010000000000000000000000000000000200000000000000000000000000000003000000000000000000000000000000040000000000000000000000000000000500000007000000000000000a0000000000000064";
        let actual:String=encoded.iter().map(|b|format!("{b:02x}")).collect();
        assert_eq!(actual,golden);
        assert_eq!(decode_reference(&encoded).unwrap(),value);
        assert_eq!(encode_reference(&decode_reference(&encoded).unwrap()).unwrap(),encoded);
    }

    #[test]
    fn reverse_reference_codec_rejects_reserved_flags_and_unknown_relations() {
        let value=ReverseReference { id:id(1), relation:Relation::Next, source:id(2), target:id(3),
            context_id:id(4), dictionary_epoch:7, issuer:id(5), issued_at_ms:10, expires_at_ms:100, revoked:false };
        let mut bytes=encode_reference(&value).unwrap(); bytes[7]=0x80;
        assert_eq!(decode_reference(&bytes),Err(DescriptorWireError::InvalidFlags));
        let mut bytes=encode_reference(&value).unwrap(); bytes[6]=255;
        assert_eq!(decode_reference(&bytes),Err(DescriptorWireError::InvalidKind));
    }
}
