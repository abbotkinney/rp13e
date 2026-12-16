//! Ham Mode: plaintext, callsign-identified messages for licensed amateur operators.
//!
//! Rules this module enforces in code (the rest is the operator's responsibility):
//! - A frame carries the sender's callsign in the clear and nothing is encrypted. There is no
//!   key parameter anywhere in this module, on purpose.
//! - The operator must supply a valid-looking callsign before anything can be built.
//! - Station identification: `IdTimer` says when an identifying frame is due. The default
//!   interval is 10 minutes (US rule, 47 CFR 97.119, from memory: NOT verified here). Other
//!   countries differ; set the interval from the local rules.
//! - `bridge_allowed` refuses to move frames between ham mode and the encrypted network.
//!
//! What this module cannot do: prove the person holds a licence, check band plans or power,
//! or decide whether LoRa modulation is legal where you are (in the US the reading of
//! 47 CFR 97.311 for LoRa is disputed; Italy is unchecked). Get a local ham to confirm.

/// Plaintext frame: `[ver=1][callsign_len][callsign][kind][payload]`.
pub const VERSION: u8 = 1;
pub const MAX_CALLSIGN: usize = 12;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    Text = 0,
    /// Identification only (callsign, no content).
    Id = 1,
    /// Position report; payload is app-defined.
    Position = 2,
    /// Net check-in.
    CheckIn = 3,
    /// Emergency traffic.
    Emergency = 4,
}

impl Kind {
    fn from_u8(b: u8) -> Option<Kind> {
        Some(match b {
            0 => Kind::Text,
            1 => Kind::Id,
            2 => Kind::Position,
            3 => Kind::CheckIn,
            4 => Kind::Emergency,
            _ => return None,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum HamError {
    BadCallsign,
    TooLong,
    Malformed,
}

/// Loose callsign shape check: 3 to 12 chars of A-Z 0-9 and `/`, at least one letter and one
/// digit. Returns the upper-cased callsign. This is a typo guard, not a licence check; the
/// app may additionally query a licence database when online.
pub fn normalize_callsign(s: &str) -> Result<String, HamError> {
    let up = s.trim().to_ascii_uppercase();
    let ok_len = (3..=MAX_CALLSIGN).contains(&up.len());
    let ok_chars = up.bytes().all(|b| b.is_ascii_uppercase() || b.is_ascii_digit() || b == b'/');
    let has_letter = up.bytes().any(|b| b.is_ascii_uppercase());
    let has_digit = up.bytes().any(|b| b.is_ascii_digit());
    if ok_len && ok_chars && has_letter && has_digit {
        Ok(up)
    } else {
        Err(HamError::BadCallsign)
    }
}

/// Build a plaintext ham frame. `max_total` is the radio's payload cap (e.g. 200 for
/// Meshtastic, 165 for MeshCore datagrams).
pub fn encode(callsign: &str, kind: Kind, payload: &[u8], max_total: usize) -> Result<Vec<u8>, HamError> {
    let cs = normalize_callsign(callsign)?;
    let total = 2 + cs.len() + 1 + payload.len();
    if total > max_total {
        return Err(HamError::TooLong);
    }
    let mut v = Vec::with_capacity(total);
    v.push(VERSION);
    v.push(cs.len() as u8);
    v.extend_from_slice(cs.as_bytes());
    v.push(kind as u8);
    v.extend_from_slice(payload);
    Ok(v)
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HamFrame {
    pub callsign: String,
    pub kind: Kind,
    pub payload: Vec<u8>,
}

pub fn decode(b: &[u8]) -> Result<HamFrame, HamError> {
    if b.len() < 4 || b[0] != VERSION {
        return Err(HamError::Malformed);
    }
    let n = b[1] as usize;
    if n > MAX_CALLSIGN || b.len() < 3 + n {
        return Err(HamError::Malformed);
    }
    let cs = std::str::from_utf8(&b[2..2 + n]).map_err(|_| HamError::Malformed)?;
    let callsign = normalize_callsign(cs)?;
    let kind = Kind::from_u8(b[2 + n]).ok_or(HamError::Malformed)?;
    Ok(HamFrame { callsign, kind, payload: b[3 + n..].to_vec() })
}

/// Tells the app when it must send an identifying frame. Time is passed in (seconds), so the
/// core stays clock-free and testable.
#[derive(Debug, Clone)]
pub struct IdTimer {
    interval_s: u64,
    last_id: Option<u64>,
    transmitted_since: bool,
}

impl IdTimer {
    /// Default 10 minutes. UNVERIFIED for any jurisdiction: confirm locally.
    pub fn new(interval_s: u64) -> Self {
        IdTimer { interval_s, last_id: None, transmitted_since: false }
    }
    pub fn default_us() -> Self {
        Self::new(600)
    }
    /// Call for every frame you transmit. Any frame built by `encode` carries the callsign, so
    /// it counts as identification.
    pub fn note_sent(&mut self, now_s: u64) {
        self.last_id = Some(now_s);
        self.transmitted_since = false;
    }
    /// Call when something is queued that does NOT go through `encode` (should not happen).
    pub fn note_unidentified_tx(&mut self) {
        self.transmitted_since = true;
    }
    /// True when an `Kind::Id` frame must go out before more traffic.
    pub fn id_due(&self, now_s: u64) -> bool {
        match self.last_id {
            None => true,
            Some(t) => now_s.saturating_sub(t) >= self.interval_s || self.transmitted_since,
        }
    }
}

/// Where a frame came from or is going to.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Domain {
    /// Unencrypted, callsign-identified ham traffic.
    Ham,
    /// The encrypted civilian network (including SOS beacons on a keyed channel).
    Encrypted,
}

/// Ham traffic must never be forwarded onto an encrypted network or the reverse: relaying
/// would either put encrypted content on amateur frequencies or expose private traffic.
pub fn bridge_allowed(from: Domain, to: Domain) -> bool {
    from == to
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn callsigns() {
        assert_eq!(normalize_callsign(" kj6abc ").unwrap(), "KJ6ABC");
        assert_eq!(normalize_callsign("IW5EDI/P").unwrap(), "IW5EDI/P");
        assert!(normalize_callsign("ABC").is_err()); // no digit
        assert!(normalize_callsign("123").is_err()); // no letter
        assert!(normalize_callsign("KJ6 ABC").is_err());
        assert!(normalize_callsign("AB").is_err());
        assert!(normalize_callsign("ABCDEFGHIJ123").is_err());
    }

    #[test]
    fn roundtrip_and_plaintext() {
        let f = encode("kj6abc", Kind::Text, b"net at 1900", 200).unwrap();
        let d = decode(&f).unwrap();
        assert_eq!(d.callsign, "KJ6ABC");
        assert_eq!(d.kind, Kind::Text);
        assert_eq!(d.payload, b"net at 1900");
        // callsign and text visible in the bytes: nothing is encrypted
        assert!(f.windows(6).any(|w| w == b"KJ6ABC"));
        assert!(f.windows(11).any(|w| w == b"net at 1900"));
    }

    #[test]
    fn refuses_without_callsign_and_when_too_long() {
        assert_eq!(encode("", Kind::Text, b"x", 200), Err(HamError::BadCallsign));
        let big = vec![b'a'; 200];
        assert_eq!(encode("KJ6ABC", Kind::Text, &big, 200), Err(HamError::TooLong));
        let ok = vec![b'a'; 200 - 2 - 6 - 1];
        assert!(encode("KJ6ABC", Kind::Text, &ok, 200).is_ok());
    }

    #[test]
    fn decode_rejects_junk() {
        assert_eq!(decode(&[]), Err(HamError::Malformed));
        assert_eq!(decode(&[9, 3, b'A', b'B', b'1', 0]), Err(HamError::Malformed));
        assert_eq!(decode(&[1, 6, b'A', b'B']), Err(HamError::Malformed));
        assert_eq!(decode(&[1, 3, b'A', b'B', b'1', 9]), Err(HamError::Malformed));
    }

    #[test]
    fn id_timer() {
        let mut t = IdTimer::default_us();
        assert!(t.id_due(0)); // never identified
        t.note_sent(100);
        assert!(!t.id_due(699));
        assert!(t.id_due(700));
        t.note_sent(700);
        assert!(!t.id_due(701));
        t.note_unidentified_tx();
        assert!(t.id_due(702));
    }

    #[test]
    fn no_bridging_between_domains() {
        assert!(bridge_allowed(Domain::Ham, Domain::Ham));
        assert!(bridge_allowed(Domain::Encrypted, Domain::Encrypted));
        assert!(!bridge_allowed(Domain::Ham, Domain::Encrypted));
        assert!(!bridge_allowed(Domain::Encrypted, Domain::Ham));
    }
}
