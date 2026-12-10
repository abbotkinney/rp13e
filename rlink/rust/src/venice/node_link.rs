//! Session with a Meshtastic node over Bluetooth, as a state machine with no I/O.
//!
//! The platform layer (Kotlin / Swift) owns the GATT connection and does exactly what
//! `pop_action` says, one action at a time (BLE writes and reads must not overlap), then
//! reports what happened:
//!
//!   connected()           GATT connected and services discovered
//!   mtu_set()             the MTU request finished (call it even if the node refused)
//!   from_radio(bytes)     the result of a ReadFromRadio (an empty read = queue drained)
//!   from_num(n)           the FromNum characteristic notified with value n
//!   disconnected()        the link dropped
//!
//! Received packets on our port come out of `pop_rx`. `send` queues a packet for the radio.
//! Handshake (per Meshtastic's client API page): MTU 512, write want_config_id, read FromRadio
//! until empty, then wait for FromNum notifications and read again.

use crate::venice::wire::{self, FromRadio, RxPacket, TxPacket};
use std::collections::VecDeque;

/// Largest application payload we hand the node. The packet limit is 240 bytes after the 16-byte
/// header, and one report says packets over 223 bytes often failed, so stay well under.
pub const MAX_PAYLOAD: usize = 200;
pub const WANTED_MTU: u16 = 512;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Action {
    RequestMtu(u16),
    /// Write these bytes to the ToRadio characteristic.
    WriteToRadio(Vec<u8>),
    /// Read the FromRadio characteristic once and report it with `from_radio`.
    ReadFromRadio,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum State {
    Disconnected,
    WaitMtu,
    /// Config download in progress; sending is not allowed yet.
    Configuring,
    Ready,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SendError {
    NotReady,
    TooLong,
}

pub struct Config {
    /// Our private port number (Meshtastic reserves 256-511 for private apps).
    pub portnum: u32,
    /// Channel index to send on (0 = primary).
    pub channel: u32,
    /// Hop limit for LoRa. Keep it small; every hop spends shared airtime. 0 = node default.
    pub hop_limit: u8,
    pub want_ack: bool,
    /// Any non-zero number; the node echoes it back when the config download is complete.
    pub config_id: u32,
}

pub struct NodeLink {
    cfg: Config,
    state: State,
    last_from_num: Option<u32>,
    next_id: u32,
    actions: VecDeque<Action>,
    rx: VecDeque<RxPacket>,
}

impl NodeLink {
    /// `id_seed` should be random; packet ids count up from it.
    pub fn new(cfg: Config, id_seed: u32) -> NodeLink {
        NodeLink { cfg, state: State::Disconnected, last_from_num: None, next_id: id_seed, actions: VecDeque::new(), rx: VecDeque::new() }
    }

    pub fn state(&self) -> State {
        self.state
    }
    pub fn pop_action(&mut self) -> Option<Action> {
        self.actions.pop_front()
    }
    pub fn pop_rx(&mut self) -> Option<RxPacket> {
        self.rx.pop_front()
    }

    pub fn connected(&mut self) {
        self.actions.clear();
        self.last_from_num = None;
        self.state = State::WaitMtu;
        self.actions.push_back(Action::RequestMtu(WANTED_MTU));
    }

    pub fn disconnected(&mut self) {
        self.actions.clear();
        self.last_from_num = None;
        self.state = State::Disconnected;
    }

    pub fn mtu_set(&mut self) {
        if self.state == State::WaitMtu {
            self.begin_config();
        }
    }

    fn begin_config(&mut self) {
        self.actions.clear();
        self.state = State::Configuring;
        self.actions.push_back(Action::WriteToRadio(wire::to_radio_want_config(self.cfg.config_id)));
        self.actions.push_back(Action::ReadFromRadio);
    }

    fn want_read(&mut self) {
        if !self.actions.iter().any(|a| *a == Action::ReadFromRadio) {
            self.actions.push_back(Action::ReadFromRadio);
        }
    }

    pub fn from_num(&mut self, n: u32) {
        if matches!(self.state, State::Disconnected | State::WaitMtu) {
            return;
        }
        let rebooted = self.last_from_num.map_or(false, |last| n < last);
        self.last_from_num = Some(n);
        if rebooted {
            self.begin_config(); // the node restarted: it forgot us
        } else {
            self.want_read();
        }
    }

    pub fn from_radio(&mut self, data: &[u8]) {
        if matches!(self.state, State::Disconnected | State::WaitMtu) {
            return;
        }
        if data.is_empty() {
            return; // drained; the next FromNum notification tells us to read again
        }
        match wire::decode_from_radio(data) {
            Some(FromRadio::Packet(p)) => {
                if p.portnum == Some(self.cfg.portnum) {
                    self.rx.push_back(p);
                }
            }
            Some(FromRadio::ConfigComplete(id)) if id == self.cfg.config_id => self.state = State::Ready,
            Some(FromRadio::Rebooted) => {
                self.begin_config();
                return;
            }
            _ => {}
        }
        self.want_read(); // keep reading until the node returns an empty read
    }

    /// Queues one packet for broadcast on our configured channel.
    pub fn send(&mut self, payload: &[u8]) -> Result<u32, SendError> {
        self.send_to(wire::BROADCAST, payload)
    }

    /// Queues a packet to a specific Meshtastic node number. The firmware remains
    /// responsible for LoRa scheduling, link ACKs and retries.
    pub fn send_to(&mut self, to: u32, payload: &[u8]) -> Result<u32, SendError> {
        if self.state != State::Ready {
            return Err(SendError::NotReady);
        }
        if payload.len() > MAX_PAYLOAD {
            return Err(SendError::TooLong);
        }
        let id = self.next_id;
        self.next_id = self.next_id.wrapping_add(1);
        let msg = wire::to_radio_packet(&TxPacket {
            to,
            channel: self.cfg.channel,
            portnum: self.cfg.portnum,
            payload,
            id,
            hop_limit: self.cfg.hop_limit,
            want_ack: self.cfg.want_ack,
        });
        self.actions.push_back(Action::WriteToRadio(msg));
        Ok(id)
    }
}}

#[cfg(test)]
mod tests {
    use super::*;

    const PORT: u32 = 300;

    fn link() -> NodeLink {
        NodeLink::new(Config { portnum: PORT, channel: 0, hop_limit: 3, want_ack: false, config_id: 77 }, 1000)
    }

    fn pkt_from_radio(port: u32, payload: &[u8]) -> Vec<u8> {
        let mp = wire::encode_mesh_packet(&TxPacket { to: wire::BROADCAST, channel: 0, portnum: port, payload, id: 5, hop_limit: 2, want_ack: false });
        let mut fr = vec![0x12, mp.len() as u8]; // FromRadio.packet = field 2
        fr.extend(mp);
        fr
    }

    fn config_complete(id: u32) -> Vec<u8> {
        let mut v = vec![0x38]; // field 7, varint
        wire::put_varint(&mut v, id as u64);
        v
    }

    fn drain(l: &mut NodeLink) -> Vec<Action> {
        std::iter::from_fn(|| l.pop_action()).collect()
    }

    fn ready() -> NodeLink {
        let mut l = link();
        l.connected();
        drain(&mut l);
        l.mtu_set();
        drain(&mut l);
        l.from_radio(&config_complete(77));
        drain(&mut l);
        assert_eq!(l.state(), State::Ready);
        l
    }

    #[test]
    fn handshake_order() {
        let mut l = link();
        assert_eq!(l.state(), State::Disconnected);
        l.connected();
        assert_eq!(drain(&mut l), vec![Action::RequestMtu(512)]);
        l.mtu_set();
        assert_eq!(drain(&mut l), vec![Action::WriteToRadio(vec![0x18, 77]), Action::ReadFromRadio]);
        assert_eq!(l.state(), State::Configuring);
        l.from_radio(&[0x08, 0x01]); // some config message: keep reading
        assert_eq!(drain(&mut l), vec![Action::ReadFromRadio]);
        l.from_radio(&config_complete(77));
        assert_eq!(l.state(), State::Ready);
        assert_eq!(drain(&mut l), vec![Action::ReadFromRadio]);
        l.from_radio(&[]); // drained
        assert!(drain(&mut l).is_empty());
    }

    #[test]
    fn config_complete_with_someone_elses_id_is_ignored() {
        let mut l = link();
        l.connected();
        l.mtu_set();
        l.from_radio(&config_complete(5));
        assert_eq!(l.state(), State::Configuring);
    }

    #[test]
    fn cannot_send_before_ready_or_too_much() {
        let mut l = link();
        assert_eq!(l.send(b"x"), Err(SendError::NotReady));
        l.connected();
        l.mtu_set();
        assert_eq!(l.send(b"x"), Err(SendError::NotReady));
        let mut l = ready();
        assert_eq!(l.send(&[0u8; 201]), Err(SendError::TooLong));
        assert!(l.send(&[0u8; 200]).is_ok());
    }

    #[test]
    fn send_writes_a_packet_with_our_port_and_counting_ids() {
        let mut l = ready();
        assert_eq!(l.send(b"abc"), Ok(1000));
        assert_eq!(l.send(b"abc"), Ok(1001));
        let acts = drain(&mut l);
        assert_eq!(acts.len(), 2);
        let Action::WriteToRadio(w) = &acts[0] else { panic!() };
        let expect = wire::to_radio_packet(&TxPacket { to: wire::BROADCAST, channel: 0, portnum: PORT, payload: b"abc", id: 1000, hop_limit: 3, want_ack: false });
        assert_eq!(w, &expect);
    }

    #[test]
    fn only_our_port_is_delivered() {
        let mut l = ready();
        l.from_radio(&pkt_from_radio(1, b"someone's text message"));
        l.from_radio(&pkt_from_radio(PORT, b"beacon"));
        let p = l.pop_rx().unwrap();
        assert_eq!(p.payload, b"beacon");
        assert!(l.pop_rx().is_none());
    }

    #[test]
    fn notify_reads_once_even_if_it_fires_many_times() {
        let mut l = ready();
        l.from_num(1);
        l.from_num(2);
        l.from_num(3);
        assert_eq!(drain(&mut l), vec![Action::ReadFromRadio]);
    }

    #[test]
    fn from_num_going_backwards_means_the_node_rebooted() {
        let mut l = ready();
        l.from_num(10);
        drain(&mut l);
        l.from_num(2);
        assert_eq!(l.state(), State::Configuring);
        assert_eq!(drain(&mut l), vec![Action::WriteToRadio(vec![0x18, 77]), Action::ReadFromRadio]);
    }

    #[test]
    fn rebooted_message_restarts_the_handshake() {
        let mut l = ready();
        l.from_radio(&[0x40, 0x01]); // field 8 varint 1 = rebooted
        assert_eq!(l.state(), State::Configuring);
        assert_eq!(drain(&mut l).len(), 2);
    }

    #[test]
    fn events_before_connect_and_after_disconnect_are_ignored() {
        let mut l = link();
        l.from_num(1);
        l.from_radio(&pkt_from_radio(PORT, b"x"));
        assert!(l.pop_rx().is_none() && l.pop_action().is_none());
        let mut l = ready();
        l.disconnected();
        l.from_radio(&pkt_from_radio(PORT, b"x"));
        assert!(l.pop_rx().is_none());
        assert_eq!(l.send(b"x"), Err(SendError::NotReady));
    }

    #[test]
    fn reconnect_starts_clean() {
        let mut l = ready();
        l.send(b"queued").unwrap();
        l.disconnected();
        l.connected();
        assert_eq!(drain(&mut l), vec![Action::RequestMtu(512)]);
    }
}
