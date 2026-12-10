//! KISS framing, AX.25 UI frames and APRS messages: how the app talks to an ordinary ham radio
//! through a Bluetooth packet modem (TNC) or a handheld with one built in.
//!
//! Pure byte codecs, no Bluetooth. The platform layer writes `frame()` output to the device's
//! write characteristic (split with `chunks`) and feeds notifications into `KissDeframer`.
//! The device's Bluetooth service and characteristic UUIDs are device-specific and are NOT here.
//!
//! Formats are from memory of the KISS, AX.25 and APRS specs, checked only by the tests below
//! (no real TNC). The same ham rules as `ham` apply: the operator's callsign is in every packet.

const FEND: u8 = 0xC0;
const FESC: u8 = 0xDB;
const TFEND: u8 = 0xDC;
const TFESC: u8 = 0xDD;

/// Wrap one AX.25 frame (no FCS) as a KISS data frame for TNC port 0.
pub fn frame(data: &[u8]) -> Vec<u8> {
    let mut v = Vec::with_capacity(data.len() + 3);
    v.push(FEND);
    v.push(0x00); // port 0, command 0 = data frame
    for &b in data {
        match b {
            FEND => v.extend_from_slice(&[FESC, TFEND]),
            FESC => v.extend_from_slice(&[FESC, TFESC]),
            _ => v.push(b),
        }
    }
    v.push(FEND);
    v
}

/// Split bytes for a Bluetooth write of at most `mtu - 3` bytes each (ATT header is 3 bytes).
pub fn chunks(bytes: &[u8], mtu: usize) -> Vec<&[u8]> {
    let n = mtu.saturating_sub(3).max(1);
    bytes.chunks(n).collect()
}

/// Reassembles KISS data frames from a byte stream that arrives in arbitrary pieces.
#[derive(Default)]
pub struct KissDeframer {
    buf: Vec<u8>,
    in_frame: bool,
    escaped: bool,
    bad: bool,
}

impl KissDeframer {
    pub fn new() -> Self {
        Self::default()
    }

    /// Feed bytes; returns every complete AX.25 frame (command 0 only, any port).
    pub fn push(&mut self, bytes: &[u8]) -> Vec<Vec<u8>> {
        let mut out = Vec::new();
        for &b in bytes {
            if b == FEND {
                if self.in_frame && !self.bad && self.buf.len() > 1 && self.buf[0] & 0x0F == 0 {
                    out.push(self.buf[1..].to_vec());
                }
                self.buf.clear();
                self.in_frame = true;
                self.escaped = false;
                self.bad = false;
                continue;
            }
            if !self.in_frame {
                continue;
            }
            if self.escaped {
                self.escaped = false;
                match b {
                    TFEND => self.buf.push(FEND),
                    TFESC => self.buf.push(FESC),
                    _ => self.bad = true,
                }
            } else if b == FESC {
                self.escaped = true;
            } else {
                self.buf.push(b);
            }
            if self.buf.len() > 600 {
                self.bad = true; // runaway frame: drop it at the next FEND
                self.buf.truncate(1);
            }
        }
        out
    }
}

// ---------------------------------------------------------------- AX.25

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Addr {
    pub call: String, // upper case, 1 to 6 chars
    pub ssid: u8,     // 0..=15
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum KissError {
    BadAddress,
    Malformed,
    TooLong,
}

impl Addr {
    /// Parse "KJ6ABC" or "KJ6ABC-9".
    pub fn parse(s: &str) -> Result<Addr, KissError> {
        let up = s.trim().to_ascii_uppercase();
        let (call, ssid) = match up.split_once('-') {
            Some((c, n)) => (c, n.parse::<u8>().map_err(|_| KissError::BadAddress)?),
            None => (up.as_str(), 0),
        };
        let ok = (1..=6).contains(&call.len())
            && call.bytes().all(|b| b.is_ascii_uppercase() || b.is_ascii_digit())
            && ssid <= 15;
        if ok {
            Ok(Addr { call: call.to_string(), ssid })
        } else {
            Err(KissError::BadAddress)
        }
    }

    /// Same, but must look like an amateur callsign (has a digit). Destinations such as
    /// "APRS" and digipeater names such as "WIDE1-1" use `parse`; people use this.
    pub fn parse_station(s: &str) -> Result<Addr, KissError> {
        let a = Addr::parse(s)?;
        if a.call.bytes().any(|b| b.is_ascii_digit()) { Ok(a) } else { Err(KissError::BadAddress) }
    }

    pub fn text(&self) -> String {
        if self.ssid == 0 {
            self.call.clone()
        } else {
            format!("{}-{}", self.call, self.ssid)
        }
    }

    fn encode(&self, last: bool, out: &mut Vec<u8>) {
        let mut c = self.call.clone().into_bytes();
        c.resize(6, b' ');
        out.extend(c.iter().map(|b| b << 1));
        out.push(0x60 | (self.ssid << 1) | last as u8);
    }

    fn decode(b: &[u8]) -> Result<(Addr, bool), KissError> {
        let call: String = b[..6].iter().map(|x| (x >> 1) as char).collect::<String>().trim_end().to_string();
        let ssid = (b[6] >> 1) & 0x0F;
        let last = b[6] & 1 == 1;
        let a = Addr::parse(&format!("{}-{}", call, ssid))?;
        Ok((a, last))
    }
}

/// Destination used for our packets: "APZ" is the APRS range for experimental software.
pub const TOCALL: &str = "APZLRA";

/// An AX.25 UI (unnumbered information) frame, the kind APRS uses.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Ui {
    pub dest: Addr,
    pub src: Addr,
    pub path: Vec<Addr>, // digipeaters, e.g. WIDE1-1
    pub info: Vec<u8>,
}

pub fn encode_ui(u: &Ui) -> Result<Vec<u8>, KissError> {
    if u.path.len() > 8 || u.info.len() > 256 {
        return Err(KissError::TooLong);
    }
    let mut v = Vec::new();
    u.dest.encode(false, &mut v);
    u.src.encode(u.path.is_empty(), &mut v);
    for (i, p) in u.path.iter().enumerate() {
        p.encode(i + 1 == u.path.len(), &mut v);
    }
    v.push(0x03); // control: UI
    v.push(0xF0); // PID: no layer 3
    v.extend_from_slice(&u.info);
    Ok(v)
}

pub fn decode_ui(b: &[u8]) -> Result<Ui, KissError> {
    let mut addrs = Vec::new();
    let mut i = 0;
    loop {
        if b.len() < i + 7 || addrs.len() >= 10 {
            return Err(KissError::Malformed);
        }
        let (a, last) = Addr::decode(&b[i..i + 7])?;
        addrs.push(a);
        i += 7;
        if last {
            break;
        }
    }
    if addrs.len() < 2 || b.len() < i + 2 || b[i] != 0x03 || b[i + 1] != 0xF0 {
        return Err(KissError::Malformed);
    }
    let dest = addrs.remove(0);
    let src = addrs.remove(0);
    Ok(Ui { dest, src, path: addrs, info: b[i + 2..].to_vec() })
}

// ---------------------------------------------------------------- APRS

pub const MAX_APRS_TEXT: usize = 67;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Aprs {
    Message { to: String, text: String, id: Option<String> },
    Ack { to: String, id: String },
    Other,
}

/// Build the info field of an APRS message: `:ADDRESSEE :text{id`.
pub fn aprs_message(to: &str, text: &str, id: Option<&str>) -> Result<Vec<u8>, KissError> {
    let to = Addr::parse_station(to)?.text();
    if text.len() > MAX_APRS_TEXT || text.bytes().any(|b| matches!(b, b'|' | b'~' | b'{' | b'\r' | b'\n') || !(32..=126).contains(&b)) {
        return Err(KissError::TooLong);
    }
    let mut s = format!(":{:<9}:{}", to, text);
    if let Some(id) = id {
        if id.is_empty() || id.len() > 5 || !id.bytes().all(|b| b.is_ascii_alphanumeric()) {
            return Err(KissError::Malformed);
        }
        s.push('{');
        s.push_str(id);
    }
    Ok(s.into_bytes())
}

pub fn aprs_ack(to: &str, id: &str) -> Result<Vec<u8>, KissError> {
    let to = Addr::parse_station(to)?.text();
    Ok(format!(":{:<9}:ack{}", to, id).into_bytes())
}

pub fn parse_aprs(info: &[u8]) -> Aprs {
    let s = match std::str::from_utf8(info) {
        Ok(s) => s,
        Err(_) => return Aprs::Other,
    };
    if s.len() < 11 || !s.starts_with(':') || s.as_bytes()[10] != b':' {
        return Aprs::Other;
    }
    let to = s[1..10].trim_end().to_string();
    let body = &s[11..];
    if let Some(id) = body.strip_prefix("ack") {
        return Aprs::Ack { to, id: id.to_string() };
    }
    match body.rsplit_once('{') {
        Some((t, id)) => Aprs::Message { to, text: t.to_string(), id: Some(id.to_string()) },
        None => Aprs::Message { to, text: body.to_string(), id: None },
    }
}

/// One call: a complete KISS frame ready to write to the device.
pub fn message_frame(
    from: &str,
    to: &str,
    text: &str,
    id: Option<&str>,
    path: &[&str],
) -> Result<Vec<u8>, KissError> {
    let ui = Ui {
        dest: Addr::parse(TOCALL)?,
        src: Addr::parse_station(from)?,
        path: path.iter().map(|p| Addr::parse(p)).collect::<Result<_, _>>()?,
        info: aprs_message(to, text, id)?,
    };
    Ok(frame(&encode_ui(&ui)?))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn kiss_escapes_and_roundtrips() {
        let data = [1, 0xC0, 2, 0xDB, 3, 0xDC, 0xDD];
        let f = frame(&data);
        assert_eq!(f[0], 0xC0);
        assert_eq!(f[1], 0x00);
        assert_eq!(*f.last().unwrap(), 0xC0);
        assert!(!f[1..f.len() - 1].contains(&0xC0)); // no stray FEND inside
        let mut d = KissDeframer::new();
        assert_eq!(d.push(&f), vec![data.to_vec()]);
    }

    #[test]
    fn deframer_handles_split_and_back_to_back_frames() {
        let a = frame(b"hello");
        let b = frame(b"world");
        let mut all = a.clone();
        all.extend_from_slice(&b);
        let mut d = KissDeframer::new();
        let mut got = Vec::new();
        for byte in &all {
            got.extend(d.push(&[*byte]));
        }
        assert_eq!(got, vec![b"hello".to_vec(), b"world".to_vec()]);
    }

    #[test]
    fn deframer_drops_garbage_and_non_data_commands() {
        let mut d = KissDeframer::new();
        assert!(d.push(&[1, 2, 3]).is_empty()); // junk before any FEND
        assert!(d.push(&[0xC0, 0x00, 0xDB, 0x01, 0xC0]).is_empty()); // bad escape
        assert!(d.push(&[0xC0, 0x01, 9, 9, 0xC0]).is_empty()); // command 1 = TXDELAY, not data
        assert_eq!(d.push(&frame(b"ok")), vec![b"ok".to_vec()]); // still works after
    }

    #[test]
    fn addresses() {
        assert_eq!(Addr::parse("kj6abc-9").unwrap(), Addr { call: "KJ6ABC".into(), ssid: 9 });
        assert_eq!(Addr::parse("WIDE1-1").unwrap().text(), "WIDE1-1");
        assert!(Addr::parse("KJ6ABC-16").is_err());
        assert!(Addr::parse("ABCDEFG1").is_err());
        assert!(Addr::parse_station("NOCALL").is_err()); // no digit
        assert!(Addr::parse("APRS").is_ok());
    }

    #[test]
    fn ax25_known_bytes() {
        // "APRS" -> 'A'<<1 = 0x82, 'P'<<1 = 0xA0, 'R'<<1 = 0xA4, 'S'<<1 = 0xA6, then two spaces 0x40.
        let ui = Ui {
            dest: Addr::parse("APRS").unwrap(),
            src: Addr::parse("KJ6ABC-9").unwrap(),
            path: vec![],
            info: b"!".to_vec(),
        };
        let b = encode_ui(&ui).unwrap();
        assert_eq!(&b[..7], &[0x82, 0xA0, 0xA4, 0xA6, 0x40, 0x40, 0x60]);
        // source: 'K'=0x4B<<1=0x96, ssid 9 -> 0x60 | 18 | end bit = 0x73
        assert_eq!(b[7], 0x96);
        assert_eq!(b[13], 0x73);
        assert_eq!(&b[14..], &[0x03, 0xF0, b'!']);
    }

    #[test]
    fn ui_roundtrip_with_path() {
        let ui = Ui {
            dest: Addr::parse(TOCALL).unwrap(),
            src: Addr::parse("KJ6ABC").unwrap(),
            path: vec![Addr::parse("WIDE1-1").unwrap(), Addr::parse("WIDE2-1").unwrap()],
            info: b"test".to_vec(),
        };
        assert_eq!(decode_ui(&encode_ui(&ui).unwrap()).unwrap(), ui);
    }

    #[test]
    fn ui_rejects_junk() {
        assert_eq!(decode_ui(&[1, 2, 3]), Err(KissError::Malformed));
        let ui = Ui { dest: Addr::parse("APRS").unwrap(), src: Addr::parse("KJ6ABC").unwrap(), path: vec![], info: vec![] };
        let mut b = encode_ui(&ui).unwrap();
        let n = b.len();
        b[n - 2] = 0x13; // not a UI control field
        assert_eq!(decode_ui(&b), Err(KissError::Malformed));
    }

    #[test]
    fn aprs_messages() {
        let m = aprs_message("n0call", "net at 1900", Some("42")).unwrap();
        assert_eq!(m, b":N0CALL   :net at 1900{42".to_vec());
        assert_eq!(
            parse_aprs(&m),
            Aprs::Message { to: "N0CALL".into(), text: "net at 1900".into(), id: Some("42".into()) }
        );
        let a = aprs_ack("KJ6ABC", "42").unwrap();
        assert_eq!(a, b":KJ6ABC   :ack42".to_vec());
        assert_eq!(parse_aprs(&a), Aprs::Ack { to: "KJ6ABC".into(), id: "42".into() });
        assert_eq!(parse_aprs(b"!3358.00N/11828.00W>"), Aprs::Other); // a position report
    }

    #[test]
    fn aprs_text_limits() {
        assert!(aprs_message("N0CALL", &"a".repeat(67), None).is_ok());
        assert!(aprs_message("N0CALL", &"a".repeat(68), None).is_err());
        assert!(aprs_message("N0CALL", "bad|char", None).is_err());
        assert!(aprs_message("N0CALL", "x", Some("toolong")).is_err());
    }

    #[test]
    fn one_call_message_frame_decodes_back() {
        let f = message_frame("kj6abc", "N0CALL-7", "hi", Some("1"), &["WIDE1-1"]).unwrap();
        let mut d = KissDeframer::new();
        let frames = d.push(&f);
        assert_eq!(frames.len(), 1);
        let ui = decode_ui(&frames[0]).unwrap();
        assert_eq!(ui.src.text(), "KJ6ABC");
        assert_eq!(ui.path[0].text(), "WIDE1-1");
        assert_eq!(
            parse_aprs(&ui.info),
            Aprs::Message { to: "N0CALL-7".into(), text: "hi".into(), id: Some("1".into()) }
        );
    }

    #[test]
    fn bluetooth_chunks() {
        let data = vec![7u8; 50];
        let c = chunks(&data, 23); // default BLE MTU: 20 usable bytes
        assert_eq!(c.iter().map(|x| x.len()).collect::<Vec<_>>(), vec![20, 20, 10]);
    }
}
