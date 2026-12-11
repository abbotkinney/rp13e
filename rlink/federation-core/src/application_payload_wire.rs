//! FAP1 bounded application-payload fragmentation carrier.
//!
//! FAP1 transports opaque bytes only. It binds each fragment to a caller-
//! supplied authenticated session identifier, but does not authenticate that
//! session, verify signatures, encrypt data, or interpret/authorize payloads.
//! The caller must validate the session before constructing a reassembler.

use std::collections::BTreeMap;

pub const FAP1_MAGIC: [u8; 4] = *b"FAP1";
pub const FAP1_VERSION: u16 = 1;
pub const MAX_MESSAGE_BYTES: usize = 1_048_576;
pub const MAX_FRAGMENT_BYTES: usize = 16_384;
pub const MAX_FRAGMENT_COUNT: usize = MAX_MESSAGE_BYTES.div_ceil(MAX_FRAGMENT_BYTES);
const HEADER_BYTES: usize = 50;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PayloadWireError {
    Truncated, BadMagic, UnsupportedVersion, InvalidFlags, InvalidIdentifier,
    InvalidLength, InvalidFragmentIndex, SessionMismatch, TransferMismatch,
    DuplicateFragment, Incomplete,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PayloadFragment {
    pub session_id: [u8; 16],
    pub transfer_id: [u8; 16],
    pub total_len: u32,
    pub fragment_index: u16,
    pub fragment_count: u16,
    pub payload: Vec<u8>,
}

impl PayloadFragment {
    pub fn validate(&self) -> Result<(), PayloadWireError> {
        if self.session_id.iter().all(|b| *b == 0) || self.transfer_id.iter().all(|b| *b == 0) {
            return Err(PayloadWireError::InvalidIdentifier);
        }
        let total = self.total_len as usize;
        if total == 0 || total > MAX_MESSAGE_BYTES || self.payload.is_empty()
            || self.payload.len() > MAX_FRAGMENT_BYTES {
            return Err(PayloadWireError::InvalidLength);
        }
        let expected_count = total.div_ceil(MAX_FRAGMENT_BYTES);
        if self.fragment_count as usize != expected_count
            || self.fragment_count as usize > MAX_FRAGMENT_COUNT
            || self.fragment_index >= self.fragment_count {
            return Err(PayloadWireError::InvalidFragmentIndex);
        }
        let start = self.fragment_index as usize * MAX_FRAGMENT_BYTES;
        let expected_len = (total - start).min(MAX_FRAGMENT_BYTES);
        if self.payload.len() != expected_len { return Err(PayloadWireError::InvalidLength); }
        Ok(())
    }

    pub fn encode(&self) -> Result<Vec<u8>, PayloadWireError> {
        self.validate()?;
        let mut out = Vec::with_capacity(HEADER_BYTES + self.payload.len());
        out.extend_from_slice(&FAP1_MAGIC);
        out.extend_from_slice(&FAP1_VERSION.to_be_bytes());
        out.extend_from_slice(&0u16.to_be_bytes());
        out.extend_from_slice(&self.session_id);
        out.extend_from_slice(&self.transfer_id);
        out.extend_from_slice(&self.total_len.to_be_bytes());
        out.extend_from_slice(&self.fragment_index.to_be_bytes());
        out.extend_from_slice(&self.fragment_count.to_be_bytes());
        out.extend_from_slice(&(self.payload.len() as u16).to_be_bytes());
        out.extend_from_slice(&self.payload);
        Ok(out)
    }

    pub fn decode(bytes: &[u8]) -> Result<Self, PayloadWireError> {
        if bytes.len() < HEADER_BYTES { return Err(PayloadWireError::Truncated); }
        if bytes[0..4] != FAP1_MAGIC { return Err(PayloadWireError::BadMagic); }
        if u16::from_be_bytes([bytes[4], bytes[5]]) != FAP1_VERSION {
            return Err(PayloadWireError::UnsupportedVersion);
        }
        if bytes[6..8] != [0, 0] { return Err(PayloadWireError::InvalidFlags); }
        let mut session_id = [0; 16]; session_id.copy_from_slice(&bytes[8..24]);
        let mut transfer_id = [0; 16]; transfer_id.copy_from_slice(&bytes[24..40]);
        let total_len = u32::from_be_bytes(bytes[40..44].try_into().map_err(|_| PayloadWireError::Truncated)?);
        let fragment_index = u16::from_be_bytes([bytes[44], bytes[45]]);
        let fragment_count = u16::from_be_bytes([bytes[46], bytes[47]]);
        let payload_len = u16::from_be_bytes([bytes[48], bytes[49]]) as usize;
        if bytes.len() != HEADER_BYTES + payload_len { return Err(PayloadWireError::InvalidLength); }
        let fragment = Self { session_id, transfer_id, total_len, fragment_index,
            fragment_count, payload: bytes[HEADER_BYTES..].to_vec() };
        fragment.validate()?;
        Ok(fragment)
    }
}

/// Bounded in-memory reassembly for one transfer. Construct only after the
/// enclosing transport authenticates the peer and binds session_id. Timeouts,
/// durable custody, replay policy and concurrency quotas belong to the caller.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PayloadReassembler {
    session_id: [u8; 16],
    transfer_id: [u8; 16],
    total_len: usize,
    fragment_count: usize,
    fragments: BTreeMap<u16, Vec<u8>>,
}

impl PayloadReassembler {
    pub fn new(session_id: [u8; 16], transfer_id: [u8; 16],
        total_len: u32, fragment_count: u16) -> Result<Self, PayloadWireError> {
        if session_id.iter().all(|b| *b == 0) || transfer_id.iter().all(|b| *b == 0) {
            return Err(PayloadWireError::InvalidIdentifier);
        }
        let total = total_len as usize;
        if total == 0 || total > MAX_MESSAGE_BYTES
            || fragment_count as usize != total.div_ceil(MAX_FRAGMENT_BYTES)
            || fragment_count as usize > MAX_FRAGMENT_COUNT {
            return Err(PayloadWireError::InvalidLength);
        }
        Ok(Self { session_id, transfer_id, total_len: total,
            fragment_count: fragment_count as usize, fragments: BTreeMap::new() })
    }

    pub fn push(&mut self, fragment: PayloadFragment) -> Result<Option<Vec<u8>>, PayloadWireError> {
        fragment.validate()?;
        if fragment.session_id != self.session_id { return Err(PayloadWireError::SessionMismatch); }
        if fragment.transfer_id != self.transfer_id || fragment.total_len as usize != self.total_len
            || fragment.fragment_count as usize != self.fragment_count {
            return Err(PayloadWireError::TransferMismatch);
        }
        if self.fragments.contains_key(&fragment.fragment_index) {
            return Err(PayloadWireError::DuplicateFragment);
        }
        self.fragments.insert(fragment.fragment_index, fragment.payload);
        if self.fragments.len() != self.fragment_count { return Ok(None); }
        let mut assembled = Vec::with_capacity(self.total_len);
        for index in 0..self.fragment_count {
            let part = self.fragments.get(&(index as u16)).ok_or(PayloadWireError::Incomplete)?;
            assembled.extend_from_slice(part);
        }
        if assembled.len() != self.total_len { return Err(PayloadWireError::InvalidLength); }
        Ok(Some(assembled))
    }

    pub fn received_fragments(&self) -> usize { self.fragments.len() }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn fragment() -> PayloadFragment {
        PayloadFragment { session_id: [1;16], transfer_id: [2;16], total_len: 5,
            fragment_index: 0, fragment_count: 1, payload: b"hello".to_vec() }
    }

    #[test]
    fn canonical_fap1_golden_vector_round_trips() {
        let frame = fragment().encode().unwrap();
        let expected = "464150310001000001010101010101010101010101010101020202020202020202020202020202020000000500000001000568656c6c6f";
        let actual: String = frame.iter().map(|b| format!("{b:02x}")).collect();
        assert_eq!(actual, expected);
        assert_eq!(PayloadFragment::decode(&frame).unwrap(), fragment());
        assert_eq!(PayloadFragment::decode(&frame).unwrap().encode().unwrap(), frame);
    }

    #[test]
    fn fragments_reassemble_out_of_order_and_preserve_bytes() {
        let bytes = vec![0x5a; MAX_FRAGMENT_BYTES + 3];
        let mut receiver = PayloadReassembler::new([1;16], [2;16], bytes.len() as u32, 2).unwrap();
        let first = PayloadFragment { session_id:[1;16], transfer_id:[2;16],
            total_len:bytes.len() as u32, fragment_index:0, fragment_count:2,
            payload:bytes[..MAX_FRAGMENT_BYTES].to_vec() };
        let last = PayloadFragment { session_id:[1;16], transfer_id:[2;16],
            total_len:bytes.len() as u32, fragment_index:1, fragment_count:2,
            payload:bytes[MAX_FRAGMENT_BYTES..].to_vec() };
        assert_eq!(receiver.push(last.clone()).unwrap(), None);
        assert_eq!(receiver.push(first).unwrap(), Some(bytes));
        assert_eq!(receiver.push(last), Err(PayloadWireError::DuplicateFragment));
    }

    #[test]
    fn rejects_wrong_session_bad_lengths_and_oversized_messages() {
        let mut frame = fragment(); frame.session_id = [9;16];
        let mut receiver = PayloadReassembler::new([1;16], [2;16], 5, 1).unwrap();
        assert_eq!(receiver.push(frame), Err(PayloadWireError::SessionMismatch));
        let mut bad = fragment(); bad.payload.push(0);
        assert_eq!(bad.encode(), Err(PayloadWireError::InvalidLength));
        assert_eq!(PayloadReassembler::new([1;16], [2;16],
            (MAX_MESSAGE_BYTES + 1) as u32, 1), Err(PayloadWireError::InvalidLength));
    }

    #[test]
    fn decoder_rejects_reserved_flags_trailing_bytes_and_zero_ids() {
        let mut bytes = fragment().encode().unwrap(); bytes[7] = 1;
        assert_eq!(PayloadFragment::decode(&bytes), Err(PayloadWireError::InvalidFlags));
        let mut bytes = fragment().encode().unwrap(); bytes.push(0);
        assert_eq!(PayloadFragment::decode(&bytes), Err(PayloadWireError::InvalidLength));
        let mut bad = fragment(); bad.transfer_id = [0;16];
        assert_eq!(bad.encode(), Err(PayloadWireError::InvalidIdentifier));
    }
}
