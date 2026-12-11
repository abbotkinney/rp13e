//! Transport-adapter conformance boundary for FAP1.
//!
//! This module checks that an adapter's declared frame/application limits and
//! fragmentation/reassembly capabilities can carry a canonical FAP1 fragment.
//! It does not implement or claim conformance for any physical transport.

use crate::application_payload_wire::{PayloadFragment, PayloadWireError};
use crate::AdapterProfileV1;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AdapterConformanceError {
    InvalidProfile,
    FrameTooLarge,
    ApplicationPayloadTooLarge,
    FragmentationUnsupported,
    ReassemblyUnsupported,
    ReassemblyCapacityTooSmall,
    Wire(PayloadWireError),
}

impl From<PayloadWireError> for AdapterConformanceError {
    fn from(value: PayloadWireError) -> Self { Self::Wire(value) }
}

/// Minimal adapter contract implemented by concrete transports. The core
/// validates FAP1 framing and declared capabilities; implementations own
/// physical I/O, queueing, link retries, and transport-specific error types.
pub trait Fap1FrameAdapter {
    type Error;

    fn profile(&self) -> &AdapterProfileV1;
    fn send_frame(&mut self, frame: &[u8]) -> Result<(), Self::Error>;
    fn receive_frame(&mut self) -> Result<Option<Vec<u8>>, Self::Error>;
}

#[derive(Debug, PartialEq, Eq)]
pub enum AdapterIoError<E> {
    Conformance(AdapterConformanceError),
    Transport(E),
}

/// Validate and send one FAP1 fragment through a concrete adapter.
pub fn send_fragment<A: Fap1FrameAdapter>(
    adapter: &mut A,
    fragment: &PayloadFragment,
) -> Result<(), AdapterIoError<A::Error>> {
    let frame = encode_for_adapter(adapter.profile(), fragment)
        .map_err(AdapterIoError::Conformance)?;
    adapter.send_frame(&frame).map_err(AdapterIoError::Transport)
}

/// Receive and validate one FAP1 fragment. None means no frame is currently
/// available; it is not a delivery acknowledgement or a timeout signal.
pub fn receive_fragment<A: Fap1FrameAdapter>(
    adapter: &mut A,
) -> Result<Option<PayloadFragment>, AdapterIoError<A::Error>> {
    let Some(frame) = adapter.receive_frame().map_err(AdapterIoError::Transport)? else {
        return Ok(None);
    };
    decode_from_adapter(adapter.profile(), &frame)
        .map(Some)
        .map_err(AdapterIoError::Conformance)
}

/// Encode a canonical FAP1 fragment only when the declared adapter profile
/// can carry it. max_frame_bytes and max_application_payload_bytes are both
/// enforced against the complete FAP1 frame, including its 50-byte header.
pub fn encode_for_adapter(
    profile: &AdapterProfileV1,
    fragment: &PayloadFragment,
) -> Result<Vec<u8>, AdapterConformanceError> {
    profile.validate().map_err(|_| AdapterConformanceError::InvalidProfile)?;
    if fragment.fragment_count > 1 && !profile.fragmentation {
        return Err(AdapterConformanceError::FragmentationUnsupported);
    }
    let frame = fragment.encode()?;
    if frame.len() > profile.max_frame_bytes as usize {
        return Err(AdapterConformanceError::FrameTooLarge);
    }
    if frame.len() > profile.max_application_payload_bytes as usize {
        return Err(AdapterConformanceError::ApplicationPayloadTooLarge);
    }
    Ok(frame)
}

/// Decode only frames that fit the adapter's declared limits and whose
/// fragmentation/reassembly requirements are supported by the receiving
/// adapter. The caller still authenticates the session before accepting it.
pub fn decode_from_adapter(
    profile: &AdapterProfileV1,
    bytes: &[u8],
) -> Result<PayloadFragment, AdapterConformanceError> {
    profile.validate().map_err(|_| AdapterConformanceError::InvalidProfile)?;
    if bytes.len() > profile.max_frame_bytes as usize {
        return Err(AdapterConformanceError::FrameTooLarge);
    }
    if bytes.len() > profile.max_application_payload_bytes as usize {
        return Err(AdapterConformanceError::ApplicationPayloadTooLarge);
    }
    let fragment = PayloadFragment::decode(bytes)?;
    if fragment.fragment_count > 1 {
        if !profile.fragmentation {
            return Err(AdapterConformanceError::FragmentationUnsupported);
        }
        if !profile.reassembly {
            return Err(AdapterConformanceError::ReassemblyUnsupported);
        }
        if profile.max_reassembly_bytes < fragment.total_len {
            return Err(AdapterConformanceError::ReassemblyCapacityTooSmall);
        }
    }
    Ok(fragment)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::application_payload_wire::MAX_FRAGMENT_BYTES;

    fn profile(frame: u32, app: u32, fragmentation: bool, reassembly: bool, capacity: u32) -> AdapterProfileV1 {
        AdapterProfileV1 { adapter_id: crate::Id([1;16]), transport_kind: 1,
            max_frame_bytes: frame, max_application_payload_bytes: app,
            fragmentation, reassembly, max_reassembly_bytes: capacity,
            link_ack: false, link_retry: false, duplicate_filter: false, streaming: false }
    }

    fn single() -> PayloadFragment {
        PayloadFragment { session_id:[1;16], transfer_id:[2;16], total_len:5,
            fragment_index:0, fragment_count:1, payload:b"hello".to_vec() }
    }

    
    #[derive(Default)]
    struct MemoryAdapter {
        profile: Option<AdapterProfileV1>,
        frames: std::collections::VecDeque<Vec<u8>>,
    }

    impl Fap1FrameAdapter for MemoryAdapter {
        type Error = &'static str;
        fn profile(&self) -> &AdapterProfileV1 { self.profile.as_ref().unwrap() }
        fn send_frame(&mut self, frame: &[u8]) -> Result<(), Self::Error> {
            self.frames.push_back(frame.to_vec());
            Ok(())
        }
        fn receive_frame(&mut self) -> Result<Option<Vec<u8>>, Self::Error> {
            Ok(self.frames.pop_front())
        }
    }

    #[test]
    fn concrete_adapter_trait_uses_the_same_validated_fap1_boundary() {
        let mut adapter = MemoryAdapter {
            profile: Some(profile(256, 256, true, true, 65_536)),
            frames: std::collections::VecDeque::new(),
        };
        let original = single();
        send_fragment(&mut adapter, &original).unwrap();
        assert_eq!(receive_fragment(&mut adapter).unwrap(), Some(original));
        assert_eq!(receive_fragment(&mut adapter).unwrap(), None);
    }

    #[test]
    fn adapter_trait_does_not_send_when_profile_rejects_frame() {
        let mut adapter = MemoryAdapter {
            profile: Some(profile(49, 49, true, true, 100)),
            frames: std::collections::VecDeque::new(),
        };
        assert_eq!(send_fragment(&mut adapter, &single()),
            Err(AdapterIoError::Conformance(AdapterConformanceError::FrameTooLarge)));
        assert!(adapter.frames.is_empty());
    }

    #[test]
    fn canonical_fragment_round_trips_across_heterogeneous_adapter_profiles() {
        let profiles = [
            profile(256, 256, true, true, 65_536),
            profile(128, 128, true, true, 65_536),
            profile(80, 80, true, true, 65_536),
        ];
        let original = single();
        let canonical = original.encode().unwrap();
        for adapter in profiles {
            let outbound = encode_for_adapter(&adapter, &original).unwrap();
            assert_eq!(outbound, canonical);
            let inbound = decode_from_adapter(&adapter, &outbound).unwrap();
            assert_eq!(inbound, original);
            assert_eq!(inbound.encode().unwrap(), canonical);
        }
    }

    #[test]
    fn rejects_profiles_that_cannot_carry_fap1_header_or_fragment() {
        let original = single();
        assert_eq!(encode_for_adapter(&profile(49, 49, true, true, 100), &original),
            Err(AdapterConformanceError::FrameTooLarge));
        assert_eq!(encode_for_adapter(&profile(256, 54, true, true, 100), &original),
            Err(AdapterConformanceError::ApplicationPayloadTooLarge));
    }

    #[test]
    fn multi_fragment_requires_fragmentation_and_receiver_reassembly_capacity() {
        let bytes = vec![0x33; MAX_FRAGMENT_BYTES + 1];
        let first = PayloadFragment { session_id:[1;16], transfer_id:[2;16],
            total_len:bytes.len() as u32, fragment_index:0, fragment_count:2,
            payload:bytes[..MAX_FRAGMENT_BYTES].to_vec() };
        let frame = first.encode().unwrap();
        assert_eq!(encode_for_adapter(&profile(20_000, 20_000, false, false, 0), &first),
            Err(AdapterConformanceError::FragmentationUnsupported));
        let no_reassembly = profile(20_000, 20_000, true, false, 100_000);
        assert_eq!(decode_from_adapter(&no_reassembly, &frame),
            Err(AdapterConformanceError::ReassemblyUnsupported));
        let too_small = profile(20_000, 20_000, true, true, 100);
        assert_eq!(decode_from_adapter(&too_small, &frame),
            Err(AdapterConformanceError::ReassemblyCapacityTooSmall));
        let compatible = profile(20_000, 20_000, true, true, 100_000);
        assert_eq!(decode_from_adapter(&compatible, &frame).unwrap(), first);
    }
}
