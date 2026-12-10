//! MeshCore companion-radio client, as a state machine with no I/O. Same idea as `node_link`,
//! but MeshCore differs in three ways:
//!
//! - Each BLE write or notification is one whole frame: `[type][data]`, little-endian, no
//!   start byte or length prefix. (Meshtastic wraps protobuf and has a read characteristic.)
//! - The node pushes notifications; there is no FromRadio read loop. When it says messages are
//!   waiting (0x83) we poll with 0x0A until it answers "no more".
//! - We send on a channel as a *channel datagram* (command 0x3E). RAW_CUSTOM packets are only
//!   processed when direct-routed in the reference firmware, so they are not used here.
//!
//! The platform layer connects to the BLE service 6E400001-B5A3-F393-E0A9-E50E24DCCA9E, writes
//! to 6E400002-... and subscribes to notifications on 6E400003-..., then:
//!
//!   connected()      services discovered and notifications enabled
//!   mtu_set()        the MTU request finished (call it even if refused)
//!   frame(bytes)     one notification from the node
//!   disconnected()   the link dropped
//!
//! and does what `pop_action` says, one action at a time. Frame layouts come from MeshCore's
//! companion-protocol page and have never been checked against a real node.

use std::collections::VecDeque;

pub const WANTED_MTU: u16 = 512;
/// Datagram payload limit on the radio side. 166 and 167 bytes are accepted by the phone-side
/// check but return TABLE_FULL permanently, so we refuse them.
pub const MAX_DATAGRAM: usize = 165;
pub const CHANNEL_NAME_MAX: usize = 32;
pub const SECRET_LEN: usize = 16;

const CMD_APP_START: u8 = 0x01;
const CMD_SYNC_NEXT: u8 = 0x0A;
const CMD_DEVICE_QUERY: u8 = 0x16;
const CMD_SET_CHANNEL: u8 = 0x20;
const CMD_SEND_CHANNEL_DATA: u8 = 0x3E;

const R_OK: u8 = 0x00;
const R_ERROR: u8 = 0x01;
const R_SELF_INFO: u8 = 0x05;
const R_NO_MORE: u8 = 0x0A;
const R_DEVICE_INFO: u8 = 0x0D;
const R_CHANNEL_DATA: u8 = 0x1B;
const P_MESSAGES_WAITING: u8 = 0x83;
/// Contact and channel text messages (v2 and v3). We ignore them but keep draining the queue.
const TEXT_MSGS: [u8; 4] = [0x07, 0x08, 0x10, 0x11];

/// Path length value meaning "flood" when sending, and "arrived direct" when receiving.
const PATH_FLOOD: u8 = 0xFF;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum McAction {
    RequestMtu(u16),
    /// Write these bytes to the RX characteristic (one frame per write).
    Write(Vec<u8>),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum McState {
    Disconnected,
    WaitMtu,
    Starting,
    Querying,
    Configuring,
    Ready,
    Failed,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum McFail {
    /// The node has fewer channel slots than our channel index.
    ChannelIndexTooHigh { max: u8 },
    /// The node refused setting up our channel (error code from the node).
    Rejected(u8),
}

#[derive(Debug, Clone, PartialEq)]
pub struct McRx {
    pub snr_db: f32,
    pub channel: u8,
    /// 0xFF means it arrived direct; anything else means it was flooded (path bytes not forwarded).
    pub path_len: u8,
    pub data_type: u16,
    pub payload: Vec<u8>,
}

#[derive(Debug, Clone, PartialEq)]
pub enum McEvent {
    Ready,
    Failed(McFail),
    Rx(McRx),
    /// The node refused a send (error code). Code 3 means its queue is full: retry later.
    SendFailed(u8),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum McSendError {
    NotReady,
    TooLong,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum McConfigError {
    NameTooLong,
    /// MeshCore says never to use an all-zero secret.
    ZeroSecret,
}

pub struct McConfig {
    pub app_name: String,
    /// Channel slot to use. Slot 0 is the built-in public channel.
    pub channel_idx: u8,
    pub channel_name: String,
    /// Some = write this channel into the node at connect time (our own key, so we are not on
    /// the public channel). None = use whatever the node already has in that slot.
    pub channel_secret: Option<[u8; SECRET_LEN]>,
    /// Datagram data type. 0xFF00-0xFFFE is MeshCore's testing range; 0x0100-0xFEFF is for
    /// registered apps.
    pub data_type: u16,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Await {
    SetChannel,
    Send,
}

pub struct McLink {
    cfg: McConfig,
    state: McState,
    awaiting: VecDeque<Await>,
    actions: VecDeque<McAction>,
    events: VecDeque<McEvent>,
}

/// CMD_APP_START: 0x01, 7 reserved bytes, optional app name.
pub fn app_start(name: &str) -> Vec<u8> {
    let mut f = vec![CMD_APP_START, 0, 0, 0, 0, 0, 0, 0];
    f.extend_from_slice(name.as_bytes());
    f
}

/// CMD_SET_CHANNEL: 0x20, index, name (32 bytes, null padded), secret (16 bytes) = 50 bytes.
pub fn set_channel(idx: u8, name: &str, secret: &[u8; SECRET_LEN]) -> Vec<u8> {
    let mut f = vec![CMD_SET_CHANNEL, idx];
    let mut n = [0u8; CHANNEL_NAME_MAX];
    n[..name.len()].copy_from_slice(name.as_bytes());
    f.extend_from_slice(&n);
    f.extend_from_slice(secret);
    f
}

/// Channel datagram, flooded: 0x3E, channel, 0xFF, data type (u16 LE), payload.
pub fn send_channel_data(idx: u8, data_type: u16, payload: &[u8]) -> Vec<u8> {
    let mut f = vec![CMD_SEND_CHANNEL_DATA, idx, PATH_FLOOD];
    f.extend_from_slice(&data_type.to_le_bytes());
    f.extend_from_slice(payload);
    f
}

/// Parses a 0x1B notification: type, SNR(i8, quarter dB), 2 reserved, channel, path_len,
/// data type (u16 LE), data length, payload.
pub fn parse_channel_data(f: &[u8]) -> Option<McRx> {
    if f.len() < 9 || f[0] != R_CHANNEL_DATA {
        return None;
    }
    let len = f[8] as usize;
    let payload = f.get(9..9 + len)?.to_vec();
    Some(McRx {
        snr_db: (f[1] as i8) as f32 / 4.0,
        channel: f[4],
        path_len: f[5],
        data_type: u16::from_le_bytes([f[6], f[7]]),
        payload,
    })
}

impl McLink {
    pub fn new(cfg: McConfig) -> Result<McLink, McConfigError> {
        if cfg.channel_name.len() > CHANNEL_NAME_MAX {
            return Err(McConfigError::NameTooLong);
        }
        if cfg.channel_secret == Some([0u8; SECRET_LEN]) {
            return Err(McConfigError::ZeroSecret);
        }
        Ok(McLink {
            cfg,
            state: McState::Disconnected,
            awaiting: VecDeque::new(),
            actions: VecDeque::new(),
            events: VecDeque::new(),
        })
    }

    pub fn state(&self) -> McState {
        self.state
    }
    pub fn pop_action(&mut self) -> Option<McAction> {
        self.actions.pop_front()
    }
    pub fn pop_event(&mut self) -> Option<McEvent> {
        self.events.pop_front()
    }

    fn reset(&mut self, state: McState) {
        self.actions.clear();
        self.awaiting.clear();
        self.state = state;
    }

    pub fn connected(&mut self) {
        self.reset(McState::WaitMtu);
        self.actions.push_back(McAction::RequestMtu(WANTED_MTU));
    }

    pub fn disconnected(&mut self) {
        self.reset(McState::Disconnected);
    }

    pub fn mtu_set(&mut self) {
        if self.state == McState::WaitMtu {
            self.state = McState::Starting;
            self.actions.push_back(McAction::Write(app_start(&self.cfg.app_name)));
        }
    }

    fn fail(&mut self, why: McFail) {
        self.reset(McState::Failed);
        self.events.push_back(McEvent::Failed(why));
    }

    fn ready(&mut self) {
        self.state = McState::Ready;
        self.events.push_back(McEvent::Ready);
        self.sync(); // drain anything that arrived while we were setting up
    }

    fn sync(&mut self) {
        if self.state == McState::Ready {
            self.actions.push_back(McAction::Write(vec![CMD_SYNC_NEXT]));
        }
    }

    /// One notification from the node.
    pub fn frame(&mut self, f: &[u8]) {
        let Some(&t) = f.first() else { return };
        if matches!(self.state, McState::Disconnected | McState::WaitMtu | McState::Failed) {
            return;
        }
        match t {
            R_SELF_INFO if self.state == McState::Starting => {
                self.state = McState::Querying;
                self.actions.push_back(McAction::Write(vec![CMD_DEVICE_QUERY, 0x03]));
            }
            R_DEVICE_INFO if self.state == McState::Querying => {
                let Some(&max) = f.get(3) else { return };
                if self.cfg.channel_idx >= max {
                    return self.fail(McFail::ChannelIndexTooHigh { max });
                }
                match self.cfg.channel_secret {
                    Some(secret) => {
                        self.state = McState::Configuring;
                        self.awaiting.push_back(Await::SetChannel);
                        let w = set_channel(self.cfg.channel_idx, &self.cfg.channel_name, &secret);
                        self.actions.push_back(McAction::Write(w));
                    }
                    None => self.ready(),
                }
            }
            R_OK | R_ERROR => {
                let code = f.get(1).copied().unwrap_or(0);
                match self.awaiting.pop_front() {
                    Some(Await::SetChannel) if t == R_OK => self.ready(),
                    Some(Await::SetChannel) => self.fail(McFail::Rejected(code)),
                    Some(Await::Send) if t == R_ERROR => self.events.push_back(McEvent::SendFailed(code)),
                    _ => {}
                }
            }
            // Always poll: an extra poll just gets "no more", but a flag that missed one reply
            // would stop us ever polling again.
            P_MESSAGES_WAITING => self.sync(),
            R_CHANNEL_DATA => {
                if let Some(rx) = parse_channel_data(f) {
                    if rx.channel == self.cfg.channel_idx && rx.data_type == self.cfg.data_type {
                        self.events.push_back(McEvent::Rx(rx));
                    }
                }
                self.sync(); // ask for the next one
            }
            R_NO_MORE => {} // drained
            x if TEXT_MSGS.contains(&x) => self.sync(), // not ours; keep draining so the queue never fills
            _ => {}
        }
    }

    /// Queues one flooded datagram on our channel.
    pub fn send(&mut self, payload: &[u8]) -> Result<(), McSendError> {
        if self.state != McState::Ready {
            return Err(McSendError::NotReady);
        }
        if payload.len() > MAX_DATAGRAM {
            return Err(McSendError::TooLong);
        }
        self.awaiting.push_back(Await::Send);
        self.actions
            .push_back(McAction::Write(send_channel_data(self.cfg.channel_idx, self.cfg.data_type, payload)));
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const DT: u16 = 0xFF42;
    const SECRET: [u8; 16] = [7; 16];

    fn cfg(secret: Option<[u8; 16]>) -> McConfig {
        McConfig { app_name: "clowncall".into(), channel_idx: 2, channel_name: "venice-sos".into(), channel_secret: secret, data_type: DT }
    }

    fn drain(l: &mut McLink) -> Vec<McAction> {
        std::iter::from_fn(|| l.pop_action()).collect()
    }
    fn events(l: &mut McLink) -> Vec<McEvent> {
        std::iter::from_fn(|| l.pop_event()).collect()
    }
    fn w(v: Vec<u8>) -> McAction {
        McAction::Write(v)
    }

    fn device_info(max_channels: u8) -> Vec<u8> {
        let mut f = vec![R_DEVICE_INFO, 8, 25, max_channels];
        f.extend_from_slice(&[0u8; 80]);
        f
    }

    fn datagram(channel: u8, dtype: u16, payload: &[u8], snr_q: i8) -> Vec<u8> {
        let mut f = vec![R_CHANNEL_DATA, snr_q as u8, 0, 0, channel, PATH_FLOOD];
        f.extend_from_slice(&dtype.to_le_bytes());
        f.push(payload.len() as u8);
        f.extend_from_slice(payload);
        f
    }

    fn ready(secret: Option<[u8; 16]>) -> McLink {
        let mut l = McLink::new(cfg(secret)).unwrap();
        l.connected();
        l.mtu_set();
        l.frame(&[R_SELF_INFO, 1, 2, 3]);
        l.frame(&device_info(8));
        if secret.is_some() {
            l.frame(&[R_OK]);
        }
        drain(&mut l);
        events(&mut l);
        assert_eq!(l.state(), McState::Ready);
        l
    }

    #[test]
    fn frame_builders_match_the_documented_layouts() {
        let a = app_start("hi");
        assert_eq!(a, vec![0x01, 0, 0, 0, 0, 0, 0, 0, b'h', b'i']);
        let c = set_channel(2, "venice-sos", &SECRET);
        assert_eq!(c.len(), 50);
        assert_eq!(&c[..2], &[0x20, 2]);
        assert_eq!(&c[2..12], b"venice-sos");
        assert!(c[12..34].iter().all(|b| *b == 0)); // null padded
        assert_eq!(&c[34..], &SECRET);
        let s = send_channel_data(2, 0xFF42, b"abc");
        assert_eq!(s, vec![0x3E, 2, 0xFF, 0x42, 0xFF, b'a', b'b', b'c']); // data type is little-endian
    }

    #[test]
    fn full_handshake_with_our_own_channel() {
        let mut l = McLink::new(cfg(Some(SECRET))).unwrap();
        l.connected();
        assert_eq!(drain(&mut l), vec![McAction::RequestMtu(512)]);
        l.mtu_set();
        assert_eq!(drain(&mut l), vec![w(app_start("clowncall"))]);
        l.frame(&[R_SELF_INFO, 1, 2, 3]);
        assert_eq!(drain(&mut l), vec![w(vec![0x16, 0x03])]);
        l.frame(&device_info(8));
        assert_eq!(l.state(), McState::Configuring);
        assert_eq!(drain(&mut l), vec![w(set_channel(2, "venice-sos", &SECRET))]);
        l.frame(&[R_OK]);
        assert_eq!(l.state(), McState::Ready);
        assert_eq!(events(&mut l), vec![McEvent::Ready]);
        assert_eq!(drain(&mut l), vec![w(vec![0x0A])]); // first drain of waiting messages
    }

    #[test]
    fn without_a_secret_we_use_the_nodes_own_channel() {
        let mut l = McLink::new(cfg(None)).unwrap();
        l.connected();
        l.mtu_set();
        l.frame(&[R_SELF_INFO]);
        l.frame(&device_info(8));
        assert_eq!(l.state(), McState::Ready);
    }

    #[test]
    fn channel_slot_beyond_what_the_node_has_fails() {
        let mut l = McLink::new(cfg(Some(SECRET))).unwrap();
        l.connected();
        l.mtu_set();
        l.frame(&[R_SELF_INFO]);
        l.frame(&device_info(2)); // slots 0 and 1 only; we want 2
        assert_eq!(l.state(), McState::Failed);
        assert_eq!(events(&mut l), vec![McEvent::Failed(McFail::ChannelIndexTooHigh { max: 2 })]);
    }

    #[test]
    fn node_refusing_our_channel_fails() {
        let mut l = McLink::new(cfg(Some(SECRET))).unwrap();
        l.connected();
        l.mtu_set();
        l.frame(&[R_SELF_INFO]);
        l.frame(&device_info(8));
        l.frame(&[R_ERROR, 6]);
        assert_eq!(events(&mut l), vec![McEvent::Failed(McFail::Rejected(6))]);
        assert_eq!(l.send(b"x"), Err(McSendError::NotReady));
    }

    #[test]
    fn config_checks() {
        let mut c = cfg(Some([0u8; 16]));
        assert!(matches!(McLink::new(c), Err(McConfigError::ZeroSecret)));
        c = cfg(Some(SECRET));
        c.channel_name = "x".repeat(33);
        assert!(matches!(McLink::new(c), Err(McConfigError::NameTooLong)));
    }

    #[test]
    fn send_limits_and_frame() {
        let mut l = McLink::new(cfg(None)).unwrap();
        assert_eq!(l.send(b"x"), Err(McSendError::NotReady));
        let mut l = ready(Some(SECRET));
        assert_eq!(l.send(&[0u8; 166]), Err(McSendError::TooLong)); // permanent TABLE_FULL on the radio
        assert!(l.send(&[0u8; 165]).is_ok());
        let acts = drain(&mut l);
        let McAction::Write(f) = &acts[0] else { panic!() };
        assert_eq!(&f[..5], &[0x3E, 2, 0xFF, 0x42, 0xFF]);
        assert_eq!(f.len(), 5 + 165);
    }

    #[test]
    fn a_refused_send_is_reported_and_an_ok_is_not() {
        let mut l = ready(Some(SECRET));
        l.send(b"a").unwrap();
        l.send(b"b").unwrap();
        l.frame(&[R_OK]);
        l.frame(&[R_ERROR, 3]); // queue full
        assert_eq!(events(&mut l), vec![McEvent::SendFailed(3)]);
    }

    #[test]
    fn messages_waiting_poll_until_no_more_and_deliver_ours() {
        let mut l = ready(Some(SECRET));
        l.frame(&[P_MESSAGES_WAITING]);
        assert_eq!(drain(&mut l), vec![w(vec![0x0A])]);
        l.frame(&[P_MESSAGES_WAITING]); // polling is idempotent: one poll per notification
        assert_eq!(drain(&mut l), vec![w(vec![0x0A])]);
        l.frame(&datagram(2, DT, b"beacon", -20));
        assert_eq!(drain(&mut l), vec![w(vec![0x0A])]); // ask for the next one
        match events(&mut l).as_slice() {
            [McEvent::Rx(r)] => {
                assert_eq!(r.payload, b"beacon");
                assert_eq!((r.channel, r.data_type, r.path_len), (2, DT, 0xFF));
                assert_eq!(r.snr_db, -5.0);
            }
            other => panic!("{other:?}"),
        }
        l.frame(&[R_NO_MORE]);
        assert!(drain(&mut l).is_empty());
        l.frame(&[P_MESSAGES_WAITING]); // a new wait after "no more" polls again
        assert_eq!(drain(&mut l), vec![w(vec![0x0A])]);
    }

    #[test]
    fn other_channels_types_and_texts_are_not_delivered_but_draining_continues() {
        let mut l = ready(Some(SECRET));
        l.frame(&[P_MESSAGES_WAITING]);
        drain(&mut l);
        l.frame(&datagram(1, DT, b"x", 0)); // other channel
        l.frame(&datagram(2, 0xFF43, b"x", 0)); // other data type
        l.frame(&[0x11, 0, 0, 0, 2, 0xFF, 0, 0, 0, 0, b'h', b'i']); // channel text (v3)
        l.frame(&[0x10, 0, 0, 0]); // contact text (v3)
        assert!(events(&mut l).is_empty());
        assert_eq!(drain(&mut l).len(), 4); // one poll per message
    }

    #[test]
    fn garbage_never_panics() {
        let mut l = ready(Some(SECRET));
        l.frame(&[]);
        l.frame(&[R_CHANNEL_DATA]);
        l.frame(&[R_CHANNEL_DATA, 0, 0, 0, 2, 0xFF, 0x42, 0xFF, 200, 1, 2]); // length runs past the end
        l.frame(&[0xEE; 40]);
        assert!(events(&mut l).is_empty());
        let mut seed = 99u32;
        for _ in 0..3000 {
            let n = (seed % 30) as usize;
            let v: Vec<u8> = (0..n).map(|_| { seed = seed.wrapping_mul(1664525).wrapping_add(1013904223); (seed >> 24) as u8 }).collect();
            l.frame(&v);
        }
    }

    #[test]
    fn disconnect_and_reconnect_start_clean() {
        let mut l = ready(Some(SECRET));
        l.send(b"queued").unwrap();
        l.disconnected();
        assert_eq!(l.send(b"x"), Err(McSendError::NotReady));
        l.frame(&datagram(2, DT, b"late", 0));
        assert!(events(&mut l).is_empty());
        l.connected();
        assert_eq!(drain(&mut l), vec![McAction::RequestMtu(512)]);
    }

    #[test]
    fn our_own_beacon_fits_with_room_to_spare() {
        const { assert!(crate::venice::beacon::BEACON_LEN <= MAX_DATAGRAM && 24 <= MAX_DATAGRAM); }
    }
}
