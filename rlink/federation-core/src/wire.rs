//! Canonical CHIRP v2 binary encoding.
//!
//! All integers are unsigned big-endian. The encoding is fixed-order and has
//! no optional padding. This is an unauthenticated serialization layer:
//! signatures/session binding are supplied by the enclosing authenticated
//! transport and are not implied by a valid decode.

use super::{ChirpKind, ChirpRecord, Id, CHIRP_SCHEMA_VERSION};

pub const CHIRP_MAGIC: [u8; 4] = *b"CHP2";
pub const MAX_DESCRIPTOR_REFS: usize = 16;
const FIXED_HEADER_BYTES: usize = 78;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum WireError {
    BadMagic,
    Truncated,
    LengthMismatch,
    UnsupportedVersion,
    InvalidKind,
    InvalidFlags,
    TooManyReferences,
    DuplicateDescriptorReference,
    InvalidRecord,
}

fn kind_to_byte(kind: ChirpKind) -> u8 {
    match kind {
        ChirpKind::Advertise => 1,
        ChirpKind::HandshakeRequest => 2,
        ChirpKind::HandshakeResponse => 3,
        ChirpKind::DescriptorQuery => 4,
        ChirpKind::DescriptorReply => 5,
        ChirpKind::RightsNotice => 6,
        ChirpKind::StandingNotice => 7,
    }
}

fn byte_to_kind(value: u8) -> Result<ChirpKind, WireError> {
    match value {
        1 => Ok(ChirpKind::Advertise),
        2 => Ok(ChirpKind::HandshakeRequest),
        3 => Ok(ChirpKind::HandshakeResponse),
        4 => Ok(ChirpKind::DescriptorQuery),
        5 => Ok(ChirpKind::DescriptorReply),
        6 => Ok(ChirpKind::RightsNotice),
        7 => Ok(ChirpKind::StandingNotice),
        _ => Err(WireError::InvalidKind),
    }
}

fn push_u16(out: &mut Vec<u8>, value: u16) { out.extend_from_slice(&value.to_be_bytes()); }
fn push_u32(out: &mut Vec<u8>, value: u32) { out.extend_from_slice(&value.to_be_bytes()); }
fn push_u64(out: &mut Vec<u8>, value: u64) { out.extend_from_slice(&value.to_be_bytes()); }

/// Encode one CHIRP v2 record. Duplicate references and invalid required
/// fields are rejected; output is canonical for the represented record.
pub fn encode_chirp(record: &ChirpRecord) -> Result<Vec<u8>, WireError> {
    if record.schema_version != CHIRP_SCHEMA_VERSION { return Err(WireError::UnsupportedVersion); }
    if record.descriptor_refs.len() > MAX_DESCRIPTOR_REFS { return Err(WireError::TooManyReferences); }
    if record.nonce.iter().all(|b| *b == 0) || record.context_id.0.iter().all(|b| *b == 0)
        || record.sender_node.0.iter().all(|b| *b == 0)
        || record.target_node.map(|id| id.0.iter().all(|b| *b == 0)).unwrap_or(false)
        || record.descriptor_refs.iter().any(|id| id.0.iter().all(|b| *b == 0))
        || record.expires_at_ms <= record.issued_at_ms { return Err(WireError::InvalidRecord); }
    let mut sorted = record.descriptor_refs.clone();
    sorted.sort_unstable();
    sorted.dedup();
    if sorted.len() != record.descriptor_refs.len() { return Err(WireError::DuplicateDescriptorReference); }

    let mut out = Vec::with_capacity(FIXED_HEADER_BYTES + record.target_node.map(|_| 16).unwrap_or(0) + record.descriptor_refs.len() * 16);
    out.extend_from_slice(&CHIRP_MAGIC);
    push_u16(&mut out, record.schema_version);
    out.push(kind_to_byte(record.kind));
    out.push(u8::from(record.target_node.is_some()));
    out.extend_from_slice(&record.context_id.0);
    out.extend_from_slice(&record.sender_node.0);
    if let Some(target) = record.target_node { out.extend_from_slice(&target.0); }
    out.extend_from_slice(&record.nonce);
    push_u32(&mut out, record.dictionary_epoch);
    push_u64(&mut out, record.issued_at_ms);
    push_u64(&mut out, record.expires_at_ms);
    push_u16(&mut out, record.descriptor_refs.len() as u16);
    for reference in &record.descriptor_refs { out.extend_from_slice(&reference.0); }
    Ok(out)
}

struct Reader<'a> { bytes: &'a [u8], offset: usize }

impl<'a> Reader<'a> {
    fn take(&mut self, len: usize) -> Result<&'a [u8], WireError> {
        let end = self.offset.checked_add(len).ok_or(WireError::LengthMismatch)?;
        if end > self.bytes.len() { return Err(WireError::Truncated); }
        let part = &self.bytes[self.offset..end];
        self.offset = end;
        Ok(part)
    }
    fn u8(&mut self) -> Result<u8, WireError> { Ok(self.take(1)?[0]) }
    fn u16(&mut self) -> Result<u16, WireError> { Ok(u16::from_be_bytes(self.take(2)?.try_into().map_err(|_| WireError::Truncated)?)) }
    fn u32(&mut self) -> Result<u32, WireError> { Ok(u32::from_be_bytes(self.take(4)?.try_into().map_err(|_| WireError::Truncated)?)) }
    fn u64(&mut self) -> Result<u64, WireError> { Ok(u64::from_be_bytes(self.take(8)?.try_into().map_err(|_| WireError::Truncated)?)) }
    fn id(&mut self) -> Result<Id, WireError> { let mut b = [0;16]; b.copy_from_slice(self.take(16)?); Ok(Id(b)) }
}

/// Decode exactly one CHIRP v2 record. Trailing bytes, reserved flag bits,
/// duplicate references, invalid identifiers and unsupported versions fail.
pub fn decode_chirp(bytes: &[u8]) -> Result<ChirpRecord, WireError> {
    if bytes.len() < FIXED_HEADER_BYTES { return Err(WireError::Truncated); }
    let mut r = Reader { bytes, offset: 0 };
    if r.take(4)? != CHIRP_MAGIC { return Err(WireError::BadMagic); }
    let schema_version = r.u16()?;
    if schema_version != CHIRP_SCHEMA_VERSION { return Err(WireError::UnsupportedVersion); }
    let kind = byte_to_kind(r.u8()?)?;
    let flags = r.u8()?;
    if flags & !1 != 0 { return Err(WireError::InvalidFlags); }
    let context_id = r.id()?;
    let sender_node = r.id()?;
    let target_node = if flags & 1 == 1 { Some(r.id()?) } else { None };
    let mut nonce = [0;16]; nonce.copy_from_slice(r.take(16)?);
    let dictionary_epoch = r.u32()?;
    let issued_at_ms = r.u64()?;
    let expires_at_ms = r.u64()?;
    let count = r.u16()? as usize;
    if count > MAX_DESCRIPTOR_REFS { return Err(WireError::TooManyReferences); }
    let expected = r.offset.checked_add(count.checked_mul(16).ok_or(WireError::LengthMismatch)?)
        .ok_or(WireError::LengthMismatch)?;
    if expected != bytes.len() { return Err(WireError::LengthMismatch); }
    let mut descriptor_refs = Vec::with_capacity(count);
    for _ in 0..count { descriptor_refs.push(r.id()?); }
    let mut sorted = descriptor_refs.clone();
    sorted.sort_unstable();
    sorted.dedup();
    if sorted.len() != descriptor_refs.len() { return Err(WireError::DuplicateDescriptorReference); }
    let record = ChirpRecord { schema_version, kind, context_id, sender_node, target_node, nonce,
        dictionary_epoch, issued_at_ms, expires_at_ms, descriptor_refs };
    if record.context_id.0.iter().all(|b| *b == 0) || record.sender_node.0.iter().all(|b| *b == 0)
        || record.target_node.map(|id| id.0.iter().all(|b| *b == 0)).unwrap_or(false)
        || record.descriptor_refs.iter().any(|id| id.0.iter().all(|b| *b == 0))
        || record.nonce.iter().all(|b| *b == 0) || record.expires_at_ms <= record.issued_at_ms {
        return Err(WireError::InvalidRecord);
    }
    Ok(record)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn id(n: u8) -> Id { let mut b = [0;16]; b[15] = n; Id(b) }
    fn record() -> ChirpRecord {
        ChirpRecord { schema_version:2, kind:ChirpKind::Advertise, context_id:id(1), sender_node:id(2),
            target_node:Some(id(3)), nonce:[4;16], dictionary_epoch:0x01020304,
            issued_at_ms:0x0102030405060708, expires_at_ms:0x1112131415161718,
            descriptor_refs:vec![id(5), id(6)] }
    }

    #[test]
    fn round_trip_is_canonical_and_fixed_order() {
        let input = record();
        let encoded = encode_chirp(&input).unwrap();
        assert_eq!(&encoded[0..4], b"CHP2");
        assert_eq!(&encoded[4..8], &[0,2,1,1]);
        let golden_hex = "434850320002010100000000000000000000000000000001000000000000000000000000000000020000000000000000000000000000000304040404040404040404040404040404010203040102030405060708111213141516171800020000000000000000000000000000000500000000000000000000000000000006";
        let golden: Vec<u8> = (0..golden_hex.len()).step_by(2)
            .map(|i| u8::from_str_radix(&golden_hex[i..i + 2], 16).unwrap()).collect();
        assert_eq!(encoded, golden);
        assert_eq!(decode_chirp(&encoded).unwrap(), input);
        assert_eq!(encode_chirp(&decode_chirp(&encoded).unwrap()).unwrap(), encoded);
    }

    #[test]
    fn rejects_trailing_truncated_duplicate_and_bad_flag_bytes() {
        let encoded = encode_chirp(&record()).unwrap();
        assert_eq!(decode_chirp(&encoded[..encoded.len()-1]), Err(WireError::LengthMismatch));
        let mut trailing = encoded.clone(); trailing.push(0);
        assert_eq!(decode_chirp(&trailing), Err(WireError::LengthMismatch));
        let mut flags = encoded.clone(); flags[7] = 0x80;
        assert_eq!(decode_chirp(&flags), Err(WireError::InvalidFlags));
        let mut duplicate = record(); duplicate.descriptor_refs = vec![id(5), id(5)];
        assert_eq!(encode_chirp(&duplicate), Err(WireError::DuplicateDescriptorReference));
    }

    #[test]
    fn rejects_unsupported_version_and_zero_nonce() {
        let mut encoded = encode_chirp(&record()).unwrap();
        encoded[5] = 3;
        assert_eq!(decode_chirp(&encoded), Err(WireError::UnsupportedVersion));
        let mut invalid = record(); invalid.nonce = [0;16];
        assert_eq!(encode_chirp(&invalid), Err(WireError::InvalidRecord));
    }

    #[test]
    fn rejects_zero_target_and_descriptor_reference_ids() {
        let mut invalid = record(); invalid.target_node = Some(Id([0;16]));
        assert_eq!(encode_chirp(&invalid), Err(WireError::InvalidRecord));

        let mut invalid = record(); invalid.descriptor_refs[0] = Id([0;16]);
        assert_eq!(encode_chirp(&invalid), Err(WireError::InvalidRecord));

        let mut encoded = encode_chirp(&record()).unwrap();
        encoded[40..56].fill(0); // target-node ID follows the 40-byte prefix when present.
        assert_eq!(decode_chirp(&encoded), Err(WireError::InvalidRecord));

        let mut encoded = encode_chirp(&record()).unwrap();
        encoded[94..110].fill(0); // first descriptor reference follows the optional target ID.
        assert_eq!(decode_chirp(&encoded), Err(WireError::InvalidRecord));
    }
}
