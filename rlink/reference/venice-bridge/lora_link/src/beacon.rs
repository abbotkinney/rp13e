//! The compact SOS beacon that crosses LoRa: 10 bytes (ACK: 4 bytes).
//!
//! byte 0     version(2) | kind(3) | code(3)
//! byte 1-3   event id (24 bits, random per event, never tied to the device)
//! byte 4-5   x offset, 2 m steps east of the service-area origin (big-endian)
//! byte 6-7   y offset, 2 m steps north of the origin (big-endian)
//! byte 8     stale(3) | accuracy(2) | flags(3: medical, can_move, group)
//! byte 9     hop budget(3) | location age in minutes(5, saturates at 31)
//!
//! An ACK is byte 0 (kind = Ack) plus the 3-byte event id.
//! No timestamp (the gateway stamps arrival) and no checksum (LoRa's own CRC covers it,
//! so make sure the CRC is enabled).

const VER: u8 = 1;
pub const BEACON_LEN: usize = 10;
pub const ACK_LEN: usize = 4;
pub const STEP_M: f64 = 2.0;
const M_PER_DEG_LAT: f64 = 111_320.0;
pub const ID_MAX: u32 = 0x00FF_FFFF;

/// Marker lifetimes in minutes, 3 bits.
pub const STALE_MINUTES: [u16; 8] = [15, 30, 60, 120, 240, 480, 720, 1440];
/// Upper bound of each accuracy bucket in metres, 2 bits.
pub const ACCURACY_M: [u16; 4] = [10, 50, 200, 500];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    Sos,
    Update,
    Cancel,
    Ack,
    Status,
}
const KINDS: [Kind; 5] = [Kind::Sos, Kind::Update, Kind::Cancel, Kind::Ack, Kind::Status];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Code {
    None,
    Trapped,
    Medical,
    Fire,
    Flood,
    Unsafe,
    Safe,
    Other,
}
const CODES: [Code; 8] =
    [Code::None, Code::Trapped, Code::Medical, Code::Fire, Code::Flood, Code::Unsafe, Code::Safe, Code::Other];

fn kind_bits(k: Kind) -> u8 {
    KINDS.iter().position(|x| *x == k).unwrap() as u8
}
fn code_bits(c: Code) -> u8 {
    CODES.iter().position(|x| *x == c).unwrap() as u8
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Flags {
    pub medical: bool,
    pub can_move: bool,
    pub group: bool,
}

/// South-west corner of the service area, shared by every phone and gateway (configuration).
/// Positions are valid inside a 131 km square above and to the east of it.
#[derive(Debug, Clone, Copy)]
pub struct Origin {
    pub lat: f64,
    pub lon: f64,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Beacon {
    pub kind: Kind,
    pub code: Code,
    pub id: u32,
    pub lat: f64,
    pub lon: f64,
    pub stale_idx: u8,
    pub accuracy_idx: u8,
    pub flags: Flags,
    pub hop_budget: u8,
    pub age_min: u8,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum BeaconError {
    BadLength,
    BadVersion,
    BadKind,
    IdTooLarge,
    OutOfArea,
    FieldRange,
}

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Packet {
    Beacon(Beacon),
    Ack { code: Code, id: u32 },
}

fn m_per_deg_lon(origin: &Origin) -> f64 {
    M_PER_DEG_LAT * origin.lat.to_radians().cos()
}

/// Smallest accuracy bucket that covers `metres`; the last bucket for anything worse.
pub fn accuracy_bucket(metres: f64) -> u8 {
    ACCURACY_M.iter().position(|b| metres <= *b as f64).unwrap_or(3) as u8
}

/// Smallest stale step that lasts at least `minutes` (capped at 24 h).
pub fn stale_bucket(minutes: u32) -> u8 {
    STALE_MINUTES.iter().position(|s| minutes <= *s as u32).unwrap_or(7) as u8
}

impl Beacon {
    pub fn encode(&self, o: &Origin) -> Result<[u8; BEACON_LEN], BeaconError> {
        if self.id > ID_MAX {
            return Err(BeaconError::IdTooLarge);
        }
        if self.stale_idx > 7 || self.accuracy_idx > 3 || self.hop_budget > 7 || self.age_min > 31 {
            return Err(BeaconError::FieldRange);
        }
        let x = ((self.lon - o.lon) * m_per_deg_lon(o) / STEP_M).round();
        let y = ((self.lat - o.lat) * M_PER_DEG_LAT / STEP_M).round();
        if !(0.0..=65535.0).contains(&x) || !(0.0..=65535.0).contains(&y) {
            return Err(BeaconError::OutOfArea);
        }
        let (x, y) = (x as u16, y as u16);
        let f = (self.flags.medical as u8) << 2 | (self.flags.can_move as u8) << 1 | self.flags.group as u8;
        Ok([
            VER << 6 | kind_bits(self.kind) << 3 | code_bits(self.code),
            (self.id >> 16) as u8,
            (self.id >> 8) as u8,
            self.id as u8,
            (x >> 8) as u8,
            x as u8,
            (y >> 8) as u8,
            y as u8,
            self.stale_idx << 5 | self.accuracy_idx << 3 | f,
            self.hop_budget << 5 | self.age_min,
        ])
    }
}

pub fn encode_ack(code: Code, id: u32) -> Result<[u8; ACK_LEN], BeaconError> {
    if id > ID_MAX {
        return Err(BeaconError::IdTooLarge);
    }
    Ok([VER << 6 | kind_bits(Kind::Ack) << 3 | code_bits(code), (id >> 16) as u8, (id >> 8) as u8, id as u8])
}

/// Decodes a 10-byte beacon or a 4-byte ACK.
pub fn decode(b: &[u8], o: &Origin) -> Result<Packet, BeaconError> {
    if b.len() != BEACON_LEN && b.len() != ACK_LEN {
        return Err(BeaconError::BadLength);
    }
    if b[0] >> 6 != VER {
        return Err(BeaconError::BadVersion);
    }
    let kind = *KINDS.get(((b[0] >> 3) & 7) as usize).ok_or(BeaconError::BadKind)?;
    let code = CODES[(b[0] & 7) as usize];
    let id = (b[1] as u32) << 16 | (b[2] as u32) << 8 | b[3] as u32;
    if b.len() == ACK_LEN {
        return if kind == Kind::Ack { Ok(Packet::Ack { code, id }) } else { Err(BeaconError::BadKind) };
    }
    if kind == Kind::Ack {
        return Err(BeaconError::BadKind);
    }
    let x = u16::from_be_bytes([b[4], b[5]]) as f64;
    let y = u16::from_be_bytes([b[6], b[7]]) as f64;
    Ok(Packet::Beacon(Beacon {
        kind,
        code,
        id,
        lat: o.lat + y * STEP_M / M_PER_DEG_LAT,
        lon: o.lon + x * STEP_M / m_per_deg_lon(o),
        stale_idx: b[8] >> 5,
        accuracy_idx: (b[8] >> 3) & 3,
        flags: Flags { medical: b[8] & 4 != 0, can_move: b[8] & 2 != 0, group: b[8] & 1 != 0 },
        hop_budget: b[9] >> 5,
        age_min: b[9] & 31,
    }))
}

#[cfg(test)]
mod tests {
    use super::*;

    // South-west of Venice's historic centre; the box reaches about 131 km north and east.
    const O: Origin = Origin { lat: 45.30, lon: 12.20 };

    fn sample() -> Beacon {
        Beacon {
            kind: Kind::Sos,
            code: Code::Trapped,
            id: 0xABCDEF,
            lat: 45.4345,
            lon: 12.3387, // near Piazza San Marco
            stale_idx: stale_bucket(30),
            accuracy_idx: accuracy_bucket(12.0),
            flags: Flags { medical: true, can_move: false, group: true },
            hop_budget: 3,
            age_min: 4,
        }
    }

    fn metres(a: (f64, f64), b: (f64, f64)) -> f64 {
        let (dlat, dlon) = ((a.0 - b.0).to_radians(), (a.1 - b.1).to_radians());
        let h = (dlat / 2.0).sin().powi(2) + a.0.to_radians().cos() * b.0.to_radians().cos() * (dlon / 2.0).sin().powi(2);
        6_371_000.0 * 2.0 * h.sqrt().asin()
    }

    #[test]
    fn is_exactly_10_bytes_and_round_trips() {
        let b = sample();
        let bytes = b.encode(&O).unwrap();
        assert_eq!(bytes.len(), 10);
        let Packet::Beacon(d) = decode(&bytes, &O).unwrap() else { panic!() };
        assert_eq!((d.kind, d.code, d.id, d.flags, d.hop_budget, d.age_min), (b.kind, b.code, b.id, b.flags, 3, 4));
        assert_eq!((d.stale_idx, d.accuracy_idx), (1, 1));
        let err = metres((b.lat, b.lon), (d.lat, d.lon));
        assert!(err < 2.0, "position off by {err} m");
    }

    #[test]
    fn ack_is_4_bytes() {
        let a = encode_ack(Code::Safe, 0x123456).unwrap();
        assert_eq!(a.len(), 4);
        assert_eq!(decode(&a, &O).unwrap(), Packet::Ack { code: Code::Safe, id: 0x123456 });
    }

    #[test]
    fn rejects_bad_input() {
        let mut b = sample();
        b.id = 0x0100_0000;
        assert_eq!(b.encode(&O), Err(BeaconError::IdTooLarge));
        let mut b = sample();
        b.lat = 44.0; // south of the origin
        assert_eq!(b.encode(&O), Err(BeaconError::OutOfArea));
        let mut b = sample();
        b.lon = 14.5; // more than 131 km east
        assert_eq!(b.encode(&O), Err(BeaconError::OutOfArea));
        let mut b = sample();
        b.hop_budget = 8;
        assert_eq!(b.encode(&O), Err(BeaconError::FieldRange));
        assert_eq!(decode(&[0u8; 7], &O), Err(BeaconError::BadLength));
        let mut bytes = sample().encode(&O).unwrap();
        bytes[0] &= 0x3F; // version 0
        assert_eq!(decode(&bytes, &O), Err(BeaconError::BadVersion));
        let mut bytes = sample().encode(&O).unwrap();
        bytes[0] = bytes[0] & !0x38 | 7 << 3; // kind 7 does not exist
        assert_eq!(decode(&bytes, &O), Err(BeaconError::BadKind));
    }

    #[test]
    fn a_4_byte_frame_that_is_not_an_ack_is_refused() {
        let mut a = encode_ack(Code::None, 1).unwrap();
        a[0] = a[0] & !0x38; // kind Sos
        assert_eq!(decode(&a, &O), Err(BeaconError::BadKind));
    }

    #[test]
    fn every_kind_code_and_stale_step_round_trips() {
        for k in KINDS.iter().filter(|k| **k != Kind::Ack) {
            for c in CODES {
                for s in 0..8u8 {
                    let mut b = sample();
                    b.kind = *k;
                    b.code = c;
                    b.stale_idx = s;
                    let Packet::Beacon(d) = decode(&b.encode(&O).unwrap(), &O).unwrap() else { panic!() };
                    assert_eq!((d.kind, d.code, d.stale_idx), (*k, c, s));
                }
            }
        }
    }

    #[test]
    fn buckets() {
        assert_eq!(accuracy_bucket(5.0), 0);
        assert_eq!(accuracy_bucket(10.0), 0);
        assert_eq!(accuracy_bucket(11.0), 1);
        assert_eq!(accuracy_bucket(9999.0), 3);
        assert_eq!(stale_bucket(1), 0);
        assert_eq!(stale_bucket(31), 2);
        assert_eq!(stale_bucket(100_000), 7);
    }
}
