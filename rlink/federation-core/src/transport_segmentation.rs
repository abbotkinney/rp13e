//! Lower-layer segmentation for canonical FAP1 frames on constrained links.
//!
//! LTS1 wraps an already-encoded FAP1 frame in transport-sized chunks. It does
//! not alter FAP1 bytes or replace FAP1's application fragmentation semantics.
//! A transport must reassemble LTS1 before calling FAP1 decode.

use crate::AdapterProfileV1;

pub const LTS1_HEADER_BYTES: usize = 36;
pub const MAX_LTS1_FRAME_BYTES: usize = 65_535;
pub const MAX_LTS1_REASSEMBLY_BYTES: usize = 1_048_576;
pub const MAX_LTS1_SEGMENTS: u16 = 4096;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SegmentationError {
    InvalidFrameLimit, InvalidAdapterProfile, EmptyFrame, FrameTooLarge, InvalidId, BadMagic,
    UnsupportedVersion, InvalidFlags, Truncated, LengthMismatch,
    InvalidGeometry, MetadataMismatch, DuplicateSegment, ReassemblyLimit, AlreadyCompleted,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TransportSegment {
    pub transfer_id: [u8; 16],
    pub total_len: u32,
    pub segment_index: u16,
    pub segment_count: u16,
    pub segment_capacity: u16,
    pub payload: Vec<u8>,
}

impl TransportSegment {
    pub fn encode(&self) -> Result<Vec<u8>, SegmentationError> {
        validate_segment(self)?;
        let mut out = Vec::with_capacity(LTS1_HEADER_BYTES + self.payload.len());
        out.extend_from_slice(b"LTS1");
        out.push(1);
        out.push(0);
        out.extend_from_slice(&0u16.to_be_bytes());
        out.extend_from_slice(&self.transfer_id);
        out.extend_from_slice(&self.total_len.to_be_bytes());
        out.extend_from_slice(&self.segment_index.to_be_bytes());
        out.extend_from_slice(&self.segment_count.to_be_bytes());
        out.extend_from_slice(&self.segment_capacity.to_be_bytes());
        out.extend_from_slice(&(self.payload.len() as u16).to_be_bytes());
        out.extend_from_slice(&self.payload);
        Ok(out)
    }

    pub fn decode(bytes: &[u8]) -> Result<Self, SegmentationError> {
        if bytes.len() < LTS1_HEADER_BYTES { return Err(SegmentationError::Truncated); }
        if &bytes[..4] != b"LTS1" { return Err(SegmentationError::BadMagic); }
        if bytes[4] != 1 { return Err(SegmentationError::UnsupportedVersion); }
        if bytes[5] != 0 || bytes[6] != 0 || bytes[7] != 0 {
            return Err(SegmentationError::InvalidFlags);
        }
        let mut transfer_id = [0u8; 16];
        transfer_id.copy_from_slice(&bytes[8..24]);
        let total_len = u32::from_be_bytes(bytes[24..28].try_into().map_err(|_| SegmentationError::Truncated)?);
        let segment_index = u16::from_be_bytes(bytes[28..30].try_into().map_err(|_| SegmentationError::Truncated)?);
        let segment_count = u16::from_be_bytes(bytes[30..32].try_into().map_err(|_| SegmentationError::Truncated)?);
        let segment_capacity = u16::from_be_bytes(bytes[32..34].try_into().map_err(|_| SegmentationError::Truncated)?);
        let payload_len = u16::from_be_bytes(bytes[34..36].try_into().map_err(|_| SegmentationError::Truncated)?) as usize;
        if bytes.len() != LTS1_HEADER_BYTES + payload_len { return Err(SegmentationError::LengthMismatch); }
        let value = Self { transfer_id, total_len, segment_index, segment_count, segment_capacity,
            payload: bytes[LTS1_HEADER_BYTES..].to_vec() };
        validate_segment(&value)?;
        Ok(value)
    }
}

fn validate_segment(s: &TransportSegment) -> Result<(), SegmentationError> {
    if s.transfer_id.iter().all(|b| *b == 0) { return Err(SegmentationError::InvalidId); }
    if s.total_len == 0 || s.total_len as usize > MAX_LTS1_REASSEMBLY_BYTES
        || s.segment_count == 0 || s.segment_count > MAX_LTS1_SEGMENTS
        || s.segment_index >= s.segment_count || s.segment_capacity == 0
        || s.payload.is_empty() || s.payload.len() > s.segment_capacity as usize {
        return Err(SegmentationError::InvalidGeometry);
    }
    let expected_count = (s.total_len as usize).div_ceil(s.segment_capacity as usize);
    if expected_count != s.segment_count as usize { return Err(SegmentationError::InvalidGeometry); }
    let expected_len = if s.segment_index + 1 < s.segment_count {
        s.segment_capacity as usize
    } else {
        s.total_len as usize - (s.segment_capacity as usize * (s.segment_count as usize - 1))
    };
    if s.payload.len() != expected_len { return Err(SegmentationError::InvalidGeometry); }
    Ok(())
}

/// Split an opaque, complete FAP1 frame into transport-sized LTS1 segments.
/// The transport frame limit includes the LTS1 header.
pub fn segment_fap1_frame(
    frame: &[u8],
    max_transport_frame_bytes: usize,
    transfer_id: [u8; 16],
) -> Result<Vec<Vec<u8>>, SegmentationError> {
    if max_transport_frame_bytes <= LTS1_HEADER_BYTES || max_transport_frame_bytes > MAX_LTS1_FRAME_BYTES {
        return Err(SegmentationError::InvalidFrameLimit);
    }
    if frame.is_empty() { return Err(SegmentationError::EmptyFrame); }
    if frame.len() > MAX_LTS1_REASSEMBLY_BYTES || frame.len() > u32::MAX as usize {
        return Err(SegmentationError::FrameTooLarge);
    }
    if transfer_id.iter().all(|b| *b == 0) { return Err(SegmentationError::InvalidId); }
    let capacity = max_transport_frame_bytes - LTS1_HEADER_BYTES;
    if capacity > u16::MAX as usize { return Err(SegmentationError::InvalidFrameLimit); }
    let count = frame.len().div_ceil(capacity);
    if count > MAX_LTS1_SEGMENTS as usize { return Err(SegmentationError::FrameTooLarge); }
    frame.chunks(capacity).enumerate().map(|(index, payload)| {
        TransportSegment {
            transfer_id, total_len: frame.len() as u32, segment_index: index as u16,
            segment_count: count as u16, segment_capacity: capacity as u16, payload: payload.to_vec(),
        }.encode()
    }).collect()
}

/// Segment a canonical FAP1 frame using the stricter of the adapter's
/// declared frame and application-payload ceilings. LTS1 segments are ordinary
/// transport payloads; the original FAP1 fragmentation flags are unchanged.
pub fn segment_for_adapter(
    profile: &AdapterProfileV1,
    frame: &[u8],
    transfer_id: [u8; 16],
) -> Result<Vec<Vec<u8>>, SegmentationError> {
    profile.validate().map_err(|_| SegmentationError::InvalidAdapterProfile)?;
    let ceiling = profile.max_frame_bytes.min(profile.max_application_payload_bytes) as usize;
    segment_fap1_frame(frame, ceiling, transfer_id)
}

/// Bounded, single-transfer reassembler. Put instances behind a separately
/// bounded map when multiple lower-layer transfers must be active at once.
#[derive(Debug, Default)]
pub struct TransportReassembler {
    transfer_id: Option<[u8; 16]>,
    total_len: usize,
    segment_count: usize,
    segment_capacity: usize,
    segments: Vec<Option<Vec<u8>>>,
    received_bytes: usize,
    completed: bool,
}

impl TransportReassembler {
    pub fn insert(&mut self, bytes: &[u8], max_reassembly_bytes: usize)
        -> Result<Option<Vec<u8>>, SegmentationError> {
        if self.completed { return Err(SegmentationError::AlreadyCompleted); }
        let s = TransportSegment::decode(bytes)?;
        if max_reassembly_bytes > MAX_LTS1_REASSEMBLY_BYTES
            || s.total_len as usize > max_reassembly_bytes {
            return Err(SegmentationError::ReassemblyLimit);
        }
        if let Some(id) = self.transfer_id {
            if id != s.transfer_id || self.total_len != s.total_len as usize
                || self.segment_count != s.segment_count as usize
                || self.segment_capacity != s.segment_capacity as usize {
                return Err(SegmentationError::MetadataMismatch);
            }
        } else {
            self.transfer_id = Some(s.transfer_id);
            self.total_len = s.total_len as usize;
            self.segment_count = s.segment_count as usize;
            self.segment_capacity = s.segment_capacity as usize;
            self.segments = vec![None; self.segment_count];
        }
        let slot = &mut self.segments[s.segment_index as usize];
        if slot.is_some() { return Err(SegmentationError::DuplicateSegment); }
        self.received_bytes = self.received_bytes.saturating_add(s.payload.len());
        if self.received_bytes > max_reassembly_bytes { return Err(SegmentationError::ReassemblyLimit); }
        *slot = Some(s.payload);
        if self.segments.iter().any(Option::is_none) { return Ok(None); }
        if self.received_bytes != self.total_len { return Err(SegmentationError::InvalidGeometry); }
        let mut frame = Vec::with_capacity(self.total_len);
        for part in &mut self.segments { frame.extend(part.take().expect("all segments present")); }
        self.completed = true;
        Ok(Some(frame))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn constrained_link_segments_reassemble_identical_fap1_bytes_out_of_order() {
        let frame: Vec<u8> = (0..997).map(|n| (n % 251) as u8).collect();
        let segments = segment_fap1_frame(&frame, 96, [7; 16]).unwrap();
        assert!(segments.iter().all(|s| s.len() <= 96));
        let mut receiver = TransportReassembler::default();
        let mut result = None;
        for segment in segments.iter().rev() {
            result = receiver.insert(segment, 2048).unwrap().or(result);
        }
        assert_eq!(result, Some(frame));
        assert_eq!(receiver.insert(&segments[0], 2048), Err(SegmentationError::AlreadyCompleted));
    }

    #[test]
    fn end_to_end_fap1_fragments_survive_lts1_link_segmentation() {
        use crate::application_payload_wire::{PayloadFragment, PayloadReassembler, MAX_FRAGMENT_BYTES};
        let payload = vec![0x6b; MAX_FRAGMENT_BYTES + 17];
        let count = payload.len().div_ceil(MAX_FRAGMENT_BYTES);
        let profile = AdapterProfileV1 {
            adapter_id: crate::Id([9; 16]), transport_kind: 3,
            max_frame_bytes: 256, max_application_payload_bytes: 200,
            fragmentation: true, reassembly: true, max_reassembly_bytes: 65_536,
            link_ack: false, link_retry: false, duplicate_filter: false, streaming: false,
        };
        let mut app_receiver = PayloadReassembler::new([1; 16], [2; 16],
            payload.len() as u32, count as u16).unwrap();
        let mut complete = None;
        for index in (0..count).rev() {
            let start = index * MAX_FRAGMENT_BYTES;
            let end = (start + MAX_FRAGMENT_BYTES).min(payload.len());
            let fragment = PayloadFragment {
                session_id: [1; 16], transfer_id: [2; 16],
                total_len: payload.len() as u32, fragment_index: index as u16,
                fragment_count: count as u16, payload: payload[start..end].to_vec(),
            };
            let fap1 = fragment.encode().unwrap();
            let link_id = [index as u8 + 1; 16];
            let link_segments = segment_for_adapter(&profile, &fap1, link_id).unwrap();
            assert!(link_segments.iter().all(|frame| frame.len() <= 200));
            let mut link_receiver = TransportReassembler::default();
            let mut restored = None;
            for segment in link_segments.iter().rev() {
                restored = link_receiver.insert(segment, 65_536).unwrap().or(restored);
            }
            let decoded = PayloadFragment::decode(&restored.unwrap()).unwrap();
            complete = app_receiver.push(decoded).unwrap().or(complete);
        }
        assert_eq!(complete, Some(payload));
    }

    #[test]
    fn adapter_profile_limits_drive_lts1_segment_size() {
        let profile = AdapterProfileV1 {
            adapter_id: crate::Id([1; 16]), transport_kind: 2,
            max_frame_bytes: 96, max_application_payload_bytes: 80,
            fragmentation: false, reassembly: false, max_reassembly_bytes: 0,
            link_ack: false, link_retry: false, duplicate_filter: false, streaming: false,
        };
        let frame = [0x55; 200];
        let segments = segment_for_adapter(&profile, &frame, [8; 16]).unwrap();
        assert!(segments.iter().all(|segment| segment.len() <= 80));
        let mut receiver = TransportReassembler::default();
        let mut output = None;
        for segment in segments { output = receiver.insert(&segment, 256).unwrap().or(output); }
        assert_eq!(output, Some(frame.to_vec()));
    }

    #[test]
    fn lts1_single_segment_matches_independent_golden_vector() {
        let frame = segment_fap1_frame(b"abc", 80, [7; 16]).unwrap().remove(0);
        let expected = "4c54533101000000070707070707070707070707070707070000000300000001002c0003616263";
        let actual: String = frame.iter().map(|b| format!("{b:02x}")).collect();
        assert_eq!(actual, expected);
        assert_eq!(TransportSegment::decode(&frame).unwrap().encode().unwrap(), frame);
    }

    #[test]
    fn exact_single_segment_round_trip_and_header_limit() {
        let frame = b"canonical FAP1 frame";
        let segments = segment_fap1_frame(frame, 128, [1; 16]).unwrap();
        assert_eq!(segments.len(), 1);
        let mut receiver = TransportReassembler::default();
        assert_eq!(receiver.insert(&segments[0], 128).unwrap(), Some(frame.to_vec()));
        assert_eq!(segment_fap1_frame(frame, LTS1_HEADER_BYTES, [1; 16]),
            Err(SegmentationError::InvalidFrameLimit));
    }

    #[test]
    fn rejects_duplicate_mixed_transfer_and_memory_over_limit() {
        let a = segment_fap1_frame(&[1; 100], 80, [1; 16]).unwrap();
        let b = segment_fap1_frame(&[2; 100], 80, [2; 16]).unwrap();
        let mut receiver = TransportReassembler::default();
        assert_eq!(receiver.insert(&a[0], 200), Ok(None));
        assert_eq!(receiver.insert(&a[0], 200), Err(SegmentationError::DuplicateSegment));
        assert_eq!(receiver.insert(&b[1], 200), Err(SegmentationError::MetadataMismatch));
        let mut limited = TransportReassembler::default();
        assert_eq!(limited.insert(&a[0], 50), Err(SegmentationError::ReassemblyLimit));
    }

    #[test]
    fn rejects_bad_wire_flags_trailing_bytes_and_zero_id() {
        let mut frame = segment_fap1_frame(b"abc", 80, [1; 16]).unwrap().remove(0);
        let mut bad_flags = frame.clone(); bad_flags[5] = 1;
        assert_eq!(TransportSegment::decode(&bad_flags), Err(SegmentationError::InvalidFlags));
        frame.push(0);
        assert_eq!(TransportSegment::decode(&frame), Err(SegmentationError::LengthMismatch));
        assert_eq!(segment_fap1_frame(b"abc", 80, [0; 16]), Err(SegmentationError::InvalidId));
    }
}
