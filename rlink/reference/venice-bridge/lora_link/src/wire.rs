//! Minimal protobuf codec for Meshtastic's ToRadio / FromRadio / MeshPacket / Data.
//!
//! Field numbers come from a third-party write-up of mesh.proto with a worked example
//! (see the test vector below), not from a real node. Verify against your firmware's
//! mesh.proto before shipping. Unknown fields are skipped, so newer firmware is fine.

pub const BROADCAST: u32 = 0xFFFF_FFFF;
pub const SERIAL_START1: u8 = 0x94;
pub const SERIAL_START2: u8 = 0xC3;
pub const SERIAL_MAX: usize = 512;

// ------------------------------------------------------------------ encode

pub fn put_varint(out: &mut Vec<u8>, mut v: u64) {
    loop {
        let b = (v & 0x7F) as u8;
        v >>= 7;
        if v == 0 {
            out.push(b);
            return;
        }
        out.push(b | 0x80);
    }
}

fn put_tag(out: &mut Vec<u8>, field: u32, wire: u8) {
    put_varint(out, ((field as u64) << 3) | wire as u64);
}
fn put_u32(out: &mut Vec<u8>, field: u32, v: u32) {
    put_tag(out, field, 0);
    put_varint(out, v as u64);
}
fn put_fixed32(out: &mut Vec<u8>, field: u32, v: u32) {
    put_tag(out, field, 5);
    out.extend_from_slice(&v.to_le_bytes());
}
fn put_bytes(out: &mut Vec<u8>, field: u32, b: &[u8]) {
    put_tag(out, field, 2);
    put_varint(out, b.len() as u64);
    out.extend_from_slice(b);
}

/// A packet we send. `hop_limit` 0 and `channel` 0 are left out (the node uses its defaults).
pub struct TxPacket<'a> {
    pub to: u32,
    pub channel: u32,
    pub portnum: u32,
    pub payload: &'a [u8],
    pub id: u32,
    pub hop_limit: u8,
    pub want_ack: bool,
}

/// Data { portnum = 1, payload = 2 }
pub fn encode_data(portnum: u32, payload: &[u8]) -> Vec<u8> {
    let mut d = Vec::with_capacity(payload.len() + 8);
    put_u32(&mut d, 1, portnum);
    put_bytes(&mut d, 2, payload);
    d
}

/// MeshPacket { to = 2, channel = 3, decoded = 4, id = 6, hop_limit = 9, want_ack = 10 }
pub fn encode_mesh_packet(p: &TxPacket) -> Vec<u8> {
    let mut m = Vec::with_capacity(p.payload.len() + 24);
    put_fixed32(&mut m, 2, p.to);
    if p.channel != 0 {
        put_u32(&mut m, 3, p.channel);
    }
    put_bytes(&mut m, 4, &encode_data(p.portnum, p.payload));
    put_fixed32(&mut m, 6, p.id);
    if p.hop_limit != 0 {
        put_u32(&mut m, 9, p.hop_limit as u32);
    }
    if p.want_ack {
        put_u32(&mut m, 10, 1);
    }
    m
}

/// ToRadio { packet = 1 }
pub fn to_radio_packet(p: &TxPacket) -> Vec<u8> {
    let mut t = Vec::new();
    put_bytes(&mut t, 1, &encode_mesh_packet(p));
    t
}

/// ToRadio { want_config_id = 3 }: asks the node to send its config, then queued packets.
pub fn to_radio_want_config(id: u32) -> Vec<u8> {
    let mut t = Vec::new();
    put_u32(&mut t, 3, id);
    t
}

/// ToRadio { disconnect = 4 }
pub fn to_radio_disconnect() -> Vec<u8> {
    let mut t = Vec::new();
    put_u32(&mut t, 4, 1);
    t
}

/// Serial / TCP framing: 0x94 0xC3, length (big-endian u16), message. BLE does not use it.
pub fn frame_stream(msg: &[u8]) -> Vec<u8> {
    let mut f = Vec::with_capacity(msg.len() + 4);
    f.extend_from_slice(&[SERIAL_START1, SERIAL_START2, (msg.len() >> 8) as u8, msg.len() as u8]);
    f.extend_from_slice(msg);
    f
}

// ------------------------------------------------------------------ decode

enum Val<'a> {
    Varint(u64),
    Fixed64(()),
    Fixed32(u32),
    Bytes(&'a [u8]),
}

fn read_varint(b: &[u8], i: &mut usize) -> Option<u64> {
    let mut v = 0u64;
    let mut shift = 0u32;
    loop {
        let byte = *b.get(*i)?;
        *i += 1;
        v |= ((byte & 0x7F) as u64) << shift;
        if byte & 0x80 == 0 {
            return Some(v);
        }
        shift += 7;
        if shift >= 64 {
            return None;
        }
    }
}

fn fields(b: &[u8]) -> Option<Vec<(u32, Val<'_>)>> {
    let mut i = 0usize;
    let mut out = Vec::new();
    while i < b.len() {
        let tag = read_varint(b, &mut i)?;
        let field = (tag >> 3) as u32;
        let val = match (tag & 7) as u8 {
            0 => Val::Varint(read_varint(b, &mut i)?),
            1 => {
                b.get(i..i + 8)?;
                i += 8;
                Val::Fixed64(())
            }
            2 => {
                let len = read_varint(b, &mut i)? as usize;
                let end = i.checked_add(len)?;
                let s = b.get(i..end)?;
                i = end;
                Val::Bytes(s)
            }
            5 => {
                let s = b.get(i..i + 4)?;
                i += 4;
                Val::Fixed32(u32::from_le_bytes(<[u8; 4]>::try_from(s).ok()?))
            }
            _ => return None,
        };
        out.push((field, val));
    }
    Some(out)
}

#[derive(Debug, Clone, PartialEq)]
pub struct RxPacket {
    pub from: u32,
    pub to: u32,
    pub id: u32,
    pub channel: u32,
    pub hop_limit: u32,
    /// None when the packet arrived encrypted (not for us, or a different key).
    pub portnum: Option<u32>,
    pub payload: Vec<u8>,
    pub encrypted: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub enum FromRadio {
    Packet(RxPacket),
    ConfigComplete(u32),
    Rebooted,
    /// Anything else (node info, config, queue status...). Safe to ignore.
    Other,
}

fn decode_data(b: &[u8]) -> Option<(Option<u32>, Vec<u8>)> {
    let mut port = None;
    let mut payload = Vec::new();
    for (f, v) in fields(b)? {
        match (f, v) {
            (1, Val::Varint(n)) => port = Some(n as u32),
            (2, Val::Bytes(p)) => payload = p.to_vec(),
            _ => {}
        }
    }
    Some((port, payload))
}

fn decode_mesh_packet(b: &[u8]) -> Option<RxPacket> {
    let mut r = RxPacket {
        from: 0,
        to: 0,
        id: 0,
        channel: 0,
        hop_limit: 0,
        portnum: None,
        payload: Vec::new(),
        encrypted: false,
    };
    for (f, v) in fields(b)? {
        match (f, v) {
            (1, Val::Fixed32(n)) => r.from = n,
            (2, Val::Fixed32(n)) => r.to = n,
            (3, Val::Varint(n)) => r.channel = n as u32,
            (4, Val::Bytes(d)) => {
                let (p, pl) = decode_data(d)?;
                r.portnum = p;
                r.payload = pl;
            }
            (5, Val::Bytes(_)) => r.encrypted = true,
            (6, Val::Fixed32(n)) => r.id = n,
            (9, Val::Varint(n)) => r.hop_limit = n as u32,
            _ => {}
        }
    }
    Some(r)
}

/// Decodes one FromRadio read from the node. None = malformed.
pub fn decode_from_radio(b: &[u8]) -> Option<FromRadio> {
    let mut res = FromRadio::Other;
    for (f, v) in fields(b)? {
        match (f, v) {
            (2, Val::Bytes(p)) => res = FromRadio::Packet(decode_mesh_packet(p)?),
            (7, Val::Varint(n)) => res = FromRadio::ConfigComplete(n as u32),
            (8, Val::Varint(n)) if n != 0 => res = FromRadio::Rebooted,
            _ => {}
        }
    }
    Some(res)
}

/// Reassembles framed messages from a serial or TCP byte stream (gateway side).
#[derive(Default)]
pub struct Deframer {
    buf: Vec<u8>,
}

impl Deframer {
    pub fn push(&mut self, data: &[u8]) -> Vec<Vec<u8>> {
        self.buf.extend_from_slice(data);
        let mut out = Vec::new();
        loop {
            let Some(pos) = self.buf.windows(2).position(|w| w == [SERIAL_START1, SERIAL_START2]) else {
                // keep a trailing start byte: its partner may arrive next
                if self.buf.last() == Some(&SERIAL_START1) {
                    let keep = self.buf.len() - 1;
                    self.buf.drain(..keep);
                } else {
                    self.buf.clear();
                }
                break;
            };
            if pos > 0 {
                self.buf.drain(..pos); // debug text or noise before the header
            }
            if self.buf.len() < 4 {
                break;
            }
            let len = ((self.buf[2] as usize) << 8) | self.buf[3] as usize;
            if len > SERIAL_MAX {
                self.buf.drain(..2); // corrupt header: resync
                continue;
            }
            if self.buf.len() < 4 + len {
                break;
            }
            out.push(self.buf[4..4 + len].to_vec());
            self.buf.drain(..4 + len);
        }
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn matches_the_published_hello_example() {
        // Worked example: ToRadio carrying "Hello" to broadcast, want_ack, id 0x94EC065B, port 1.
        let want = [
            0x0a, 0x17, 0x15, 0xff, 0xff, 0xff, 0xff, 0x22, 0x09, 0x08, 0x01, 0x12, 0x05, 0x48, 0x65, 0x6c, 0x6c,
            0x6f, 0x35, 0x5b, 0x06, 0xec, 0x94, 0x50, 0x01,
        ];
        let got = to_radio_packet(&TxPacket {
            to: BROADCAST,
            channel: 0,
            portnum: 1,
            payload: b"Hello",
            id: 0x94EC065B,
            hop_limit: 0,
            want_ack: true,
        });
        assert_eq!(got, want);
    }

    #[test]
    fn want_config_is_tag_3_varint() {
        assert_eq!(to_radio_want_config(5), vec![0x18, 0x05]);
        assert_eq!(to_radio_want_config(300), vec![0x18, 0xAC, 0x02]);
    }

    #[test]
    fn private_port_numbers_need_two_varint_bytes() {
        let d = encode_data(300, b"x");
        assert_eq!(&d[..3], &[0x08, 0xAC, 0x02]);
    }

    #[test]
    fn decodes_a_received_packet() {
        let tx = TxPacket { to: BROADCAST, channel: 2, portnum: 300, payload: b"abc", id: 7, hop_limit: 3, want_ack: false };
        let mut mp = encode_mesh_packet(&tx);
        let mut from = Vec::new();
        put_fixed32(&mut from, 1, 0x1122_3344);
        from.append(&mut mp);
        let mut fr = Vec::new();
        put_u32(&mut fr, 1, 9); // FromRadio.id
        put_bytes(&mut fr, 2, &from);
        let FromRadio::Packet(p) = decode_from_radio(&fr).unwrap() else { panic!() };
        assert_eq!((p.from, p.to, p.id, p.channel, p.hop_limit), (0x1122_3344, BROADCAST, 7, 2, 3));
        assert_eq!((p.portnum, p.payload.as_slice(), p.encrypted), (Some(300), &b"abc"[..], false));
    }

    #[test]
    fn config_complete_rebooted_and_unknown_fields() {
        let mut a = Vec::new();
        put_u32(&mut a, 7, 42);
        assert_eq!(decode_from_radio(&a), Some(FromRadio::ConfigComplete(42)));
        let mut b = Vec::new();
        put_u32(&mut b, 8, 1);
        assert_eq!(decode_from_radio(&b), Some(FromRadio::Rebooted));
        let mut c = Vec::new();
        put_bytes(&mut c, 4, b"node info we ignore");
        put_fixed32(&mut c, 99, 1); // unknown field is skipped
        assert_eq!(decode_from_radio(&c), Some(FromRadio::Other));
    }

    #[test]
    fn garbage_does_not_panic() {
        assert!(decode_from_radio(&[0xFF; 5]).is_none());
        assert!(decode_from_radio(&[0x12, 0x40, 1, 2]).is_none()); // length runs past the end
        let _ = decode_from_radio(&[]);
        let mut seed = 12345u32;
        for _ in 0..2000 {
            let v: Vec<u8> = (0..(seed % 40)).map(|_| { seed = seed.wrapping_mul(1664525).wrapping_add(1013904223); (seed >> 24) as u8 }).collect();
            let _ = decode_from_radio(&v);
        }
    }

    #[test]
    fn deframer_handles_split_reads_noise_and_corrupt_lengths() {
        let m1 = to_radio_want_config(1);
        let m2 = to_radio_disconnect();
        let mut stream = b"debug text".to_vec();
        stream.extend(frame_stream(&m1));
        stream.extend_from_slice(&[0x94, 0xC3, 0xFF, 0xFF]); // corrupt: length > 512
        stream.extend(frame_stream(&m2));
        let mut d = Deframer::default();
        let mut got = Vec::new();
        for chunk in stream.chunks(3) {
            got.extend(d.push(chunk));
        }
        assert_eq!(got, vec![m1, m2]);
    }
}
