//! Strict structural parser for existing RP13/RP13E frame profiles.
//!
//! This module does not authenticate tags or implement encryption. In
//! particular, the x256 profile remains experimental and its 24-bit tag must
//! be verified by a separately reviewed security implementation.

pub const RP13_FRAME_LEN: usize = 13;
pub const X256_WIRE_LEN: usize = 19;
pub const X256_TAG_LEN: usize = 3;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum EnvelopeError {
    BadLength,
    BadHeader,
    BadCounter,
    UnsupportedOpcode,
    BadSenderId,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct X256View<'a> {
    pub outer_header: u8,
    pub context_selector: u8,
    pub counter: u16,
    pub inner_frame: &'a [u8; RP13_FRAME_LEN],
    pub tag: &'a [u8; X256_TAG_LEN],
}

/// Validate only the exact RP13 v1 frame length. Opcode-specific semantics
/// remain with the RP13 codec/adapter.
pub fn parse_rp13_v1(frame: &[u8]) -> Result<&[u8; RP13_FRAME_LEN], EnvelopeError> {
    frame.try_into().map_err(|_| EnvelopeError::BadLength)
}

/// Extract the sender using the experimental x256 reference profile's
/// opcode-specific offsets. This is not a universal RP13 node-ID parser.
pub fn x256_sender_id(frame: &[u8; RP13_FRAME_LEN]) -> Result<u16, EnvelopeError> {
    let sender = match frame[0] {
        0x22 => u16::from_be_bytes([frame[3], frame[4]]),
        0x23 | 0x24 => u16::from_be_bytes([frame[1], frame[2]]),
        _ => return Err(EnvelopeError::UnsupportedOpcode),
    };
    if sender == 0 || sender >= 0xff00 {
        return Err(EnvelopeError::BadSenderId);
    }
    Ok(sender)
}

/// Parse the current 19-byte experimental x256 layout. The returned tag is
/// unverified; callers must not treat structural parsing as authentication.
pub fn parse_x256(bytes: &[u8]) -> Result<X256View<'_>, EnvelopeError> {
    if bytes.len() != X256_WIRE_LEN {
        return Err(EnvelopeError::BadLength);
    }
    let outer_header = bytes[0];
    if (outer_header >> 6) != 0b01 || (outer_header & 0x01) != 1 {
        return Err(EnvelopeError::BadHeader);
    }
    let counter = u16::from_be_bytes([bytes[1], bytes[2]]);
    if counter == 0 || counter == u16::MAX {
        return Err(EnvelopeError::BadCounter);
    }
    let inner_frame: &[u8; RP13_FRAME_LEN] = bytes[3..16]
        .try_into()
        .map_err(|_| EnvelopeError::BadLength)?;
    // Validate the sender field before exposing the parsed packet.
    x256_sender_id(inner_frame)?;
    let tag: &[u8; X256_TAG_LEN] = bytes[16..19]
        .try_into()
        .map_err(|_| EnvelopeError::BadLength)?;
    Ok(X256View {
        outer_header,
        context_selector: (outer_header >> 1) & 0x1f,
        counter,
        inner_frame,
        tag,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    const VALID: [u8; X256_WIRE_LEN] = [
        0x43, 0x00, 0x01, 0x23, 0x00, 0x0a, 0x01, 0x01, 0xff, 0x80,
        0x00, 0x02, 0x00, 0x03, 0x00, 0x04, 0xa8, 0x09, 0xb6,
    ];

    #[test]
    fn parses_existing_x256_layout_without_claiming_authentication() {
        let view = parse_x256(&VALID).unwrap();
        assert_eq!(view.context_selector, 1);
        assert_eq!(view.counter, 1);
        assert_eq!(x256_sender_id(view.inner_frame), Ok(10));
        assert_eq!(view.tag, &[0xa8, 0x09, 0xb6]);
    }

    #[test]
    fn rejects_wrong_length_header_and_counter() {
        assert_eq!(parse_x256(&VALID[..18]), Err(EnvelopeError::BadLength));
        let mut bad_header = VALID;
        bad_header[0] &= 0xfe;
        assert_eq!(parse_x256(&bad_header), Err(EnvelopeError::BadHeader));
        let mut bad_counter = VALID;
        bad_counter[1] = 0;
        bad_counter[2] = 0;
        assert_eq!(parse_x256(&bad_counter), Err(EnvelopeError::BadCounter));
    }

    #[test]
    fn rejects_unknown_opcode_and_non_unicast_sender() {
        let mut unknown = VALID;
        unknown[3] = 0x99;
        assert_eq!(parse_x256(&unknown), Err(EnvelopeError::UnsupportedOpcode));
        let mut anycast = VALID;
        anycast[4] = 0xff;
        anycast[5] = 0x01;
        assert_eq!(parse_x256(&anycast), Err(EnvelopeError::BadSenderId));
    }

    #[test]
    fn rp13_parser_preserves_exact_thirteen_byte_contract() {
        let frame = &VALID[3..16];
        assert!(parse_rp13_v1(frame).is_ok());
        assert_eq!(parse_rp13_v1(&frame[..12]), Err(EnvelopeError::BadLength));
    }
}
