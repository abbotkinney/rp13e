//! What may go onto LoRa, and when. Airtime is the scarce resource, so each priority class
//! gets a share of the duty-cycle budget; SOS may borrow what lower classes have not used.
//!
//! The mesh core floods everything to every peer. Put a `Gate` in front of the LoRa peer and
//! only forward a frame when `class_for` returns a class and `try_send` says yes.

/// LoRa airtime in ms for a whole packet of `total_bytes` at 125 kHz (coding rate 4/5, 8-symbol
/// preamble, explicit header, CRC on). Semtech's formula.
pub fn airtime_ms(total_bytes: usize, sf: u8) -> f64 {
    airtime_ms_bw(total_bytes, sf, 125_000)
}

/// Same, for any bandwidth (MeshCore's default is 62.5 kHz, which doubles the airtime).
pub fn airtime_ms_bw(total_bytes: usize, sf: u8, bw_hz: u32) -> f64 {
    let tsym = (1u32 << sf) as f64 / bw_hz as f64 * 1000.0;
    let de = if tsym > 16.0 { 1 } else { 0 }; // low-data-rate optimisation
    let num = 8 * total_bytes as i64 - 4 * sf as i64 + 28 + 16;
    let denom = 4 * (sf as i64 - 2 * de);
    let npay = 8 + ((num as f64 / denom as f64).ceil().max(0.0) as i64) * 5;
    (8.0 + 4.25 + npay as f64) * tsym
}

/// Meshtastic's 16-byte packet header plus our estimate (4 bytes) of the Data wrapper.
pub const MESH_OVERHEAD: usize = 20;
/// MeshCore group-data packet at its origin: header, path length, channel hash, 2-byte MAC and
/// the data type and length: about 10 bytes, plus one byte per repeater hop (unverified estimate).
pub const MESHCORE_OVERHEAD: usize = 10;

/// Default airtime shares (Sos, Ack, Status, Chat). Most traffic is text, so chat gets half;
/// SOS keeps 30% of its own and may also borrow whatever the others have left. A guess to
/// tune in a field test.
pub const DEFAULT_SHARES: [f64; 4] = [0.3, 0.1, 0.1, 0.5];

/// Self-imposed US airtime share (not a legal limit). A guess to tune in a field test.
pub const US_POLICY_DUTY: f64 = 0.10;
/// Meshtastic's US default modem preset as I recall it (SF11, 250 kHz): verify on a real node.
/// Under 47 CFR 15.247 a 250 kHz signal is not "digital modulation" (that needs a 500 kHz 6 dB
/// bandwidth), so the frequency-hopping dwell limit would apply: see `MAX_DWELL_MS`.
pub const US_LONG_FAST: (u8, u32) = (11, 250_000);
/// SF11 at 500 kHz: the digital-modulation (DTS) route, no dwell limit. Default for the US preset.
pub const US_DTS_500: (u8, u32) = (11, 500_000);
/// Frequency-hopping dwell limit (15.247(a)(1)): 0.4 s on one channel per 10 s window, as I
/// read the rule for signals of 250 kHz or more. Not checked against the primary text.
pub const MAX_DWELL_MS: f64 = 400.0;
/// Narrowest bandwidth treated as digital modulation (DTS). Real compliance is about the 6 dB
/// bandwidth of the actual signal, which only a measurement or the radio's grant can show.
pub const DTS_MIN_BW_HZ: u32 = 500_000;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Class {
    Sos = 0,
    Ack = 1,
    Status = 2,
    Chat = 3,
}

/// Which class (if any) a mesh frame belongs to. Voice notes, gossip (INV/REQ), hellos and
/// anything long return None and never go to LoRa. `ftype` is the mesh core's frame type
/// (T_MSG = 1, T_ACK = 2, T_SOS = 3).
pub fn class_for(ftype: u8, payload_len: usize, max_chat: usize) -> Option<Class> {
    match ftype {
        3 => Some(Class::Sos),
        2 => Some(Class::Ack),
        1 if payload_len <= max_chat => Some(Class::Chat),
        _ => None,
    }
}

pub struct Gate {
    sf: u8,
    overhead: usize,
    bw_hz: u32,
    tokens: [f64; 4], // airtime in ms each class may still spend
    cap: [f64; 4],
    rate: [f64; 4], // ms of airtime earned per ms of wall time
    last_ms: u64,
    /// Longest single transmission allowed (None = no limit).
    max_airtime_ms: Option<f64>,
}

impl Gate {
    /// `duty`: 0.01 for a 1% sub-band. `shares`: fraction of the budget per class (Sos, Ack,
    /// Status, Chat), summing to 1. `burst_ms`: how much unused budget may pile up.
    pub fn new(sf: u8, duty: f64, shares: [f64; 4], burst_ms: u64, now_ms: u64) -> Gate {
        let rate = shares.map(|s| s * duty);
        let cap = rate.map(|r| r * burst_ms as f64);
        Gate { sf, overhead: MESH_OVERHEAD, bw_hz: 125_000, tokens: cap, cap, rate, last_ms: now_ms, max_airtime_ms: None }
    }

    /// Defaults: `DEFAULT_SHARES` (SOS 30%, ACK 10%, status 10%, chat 50%) of a 1% band
    /// with a 10-minute burst. These shares are a guess to tune in a field test.
    pub fn default_eu868(sf: u8, now_ms: u64) -> Gate {
        Gate::new(sf, 0.01, DEFAULT_SHARES, 600_000, now_ms)
    }

    /// US 902-928 MHz preset. The US has no 1% duty-cycle law like EU868, so this budget is a
    /// POLICY we choose to keep the shared channel usable (10% of airtime, same class shares,
    /// 10-minute burst). Part 15 rules (e.g. 47 CFR 15.247 dwell and bandwidth limits) still
    /// apply to the radio settings; not checked here, confirm before shipping.
    /// `sf` and `bw_hz` are the radio's modem settings; use `US_DTS_500`. Below 500 kHz the gate
    /// refuses any packet longer than `MAX_DWELL_MS`, so `US_LONG_FAST` will refuse most chat.
    pub fn default_us915(sf: u8, bw_hz: u32, now_ms: u64) -> Gate {
        let mut g = Gate::new(sf, US_POLICY_DUTY, DEFAULT_SHARES, 600_000, now_ms)
            .with_link(MESH_OVERHEAD, bw_hz);
        if bw_hz < DTS_MIN_BW_HZ {
            g.max_airtime_ms = Some(MAX_DWELL_MS);
        }
        g
    }

    /// Per-packet overhead and channel bandwidth of the radio in use (defaults: Meshtastic, 125 kHz).
    pub fn with_link(mut self, overhead: usize, bw_hz: u32) -> Gate {
        self.overhead = overhead;
        self.bw_hz = bw_hz;
        self
    }

    fn refill(&mut self, now_ms: u64) {
        let dt = now_ms.saturating_sub(self.last_ms) as f64;
        self.last_ms = self.last_ms.max(now_ms);
        for i in 0..4 {
            self.tokens[i] = (self.tokens[i] + self.rate[i] * dt).min(self.cap[i]);
        }
    }

    /// Spends airtime for one packet carrying `payload_len` application bytes.
    /// True = send it now; false = drop (or keep for later, the caller decides).
    pub fn try_send(&mut self, now_ms: u64, class: Class, payload_len: usize) -> bool {
        self.refill(now_ms);
        let cost = airtime_ms_bw(payload_len + self.overhead, self.sf, self.bw_hz);
        if self.max_airtime_ms.map_or(false, |m| cost > m) {
            return false; // would break the dwell limit whatever the budget says
        }
        let i = class as usize;
        if self.tokens[i] >= cost {
            self.tokens[i] -= cost;
            return true;
        }
        if class != Class::Sos {
            return false;
        }
        // SOS may use what ACK, status and chat have left, but only if that covers it.
        let short = cost - self.tokens[0];
        let spare: f64 = self.tokens[1..].iter().sum();
        if spare < short {
            return false;
        }
        let mut need = short;
        self.tokens[0] = 0.0;
        for t in self.tokens[1..].iter_mut() {
            let take = t.min(need);
            *t -= take;
            need -= take;
        }
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn airtime_matches_the_earlier_estimates() {
        assert!((airtime_ms(10, 9) - 144.4).abs() < 1.0);
        assert!((airtime_ms(21, 9) - 185.3).abs() < 1.0);
        assert!((airtime_ms(10, 7) - 41.0).abs() < 1.0);
        assert!((airtime_ms(100, 9) - 553.5).abs() < 1.5);
    }

    #[test]
    fn half_the_bandwidth_roughly_doubles_airtime() {
        let a = airtime_ms_bw(30, 9, 125_000);
        let b = airtime_ms_bw(30, 9, 62_500);
        assert!(b > 1.9 * a && b < 2.1 * a, "{a} vs {b}");
    }

    #[test]
    fn us915_gives_ten_times_the_eu_budget_at_equal_settings() {
        let count = |mut g: Gate| {
            let mut n = 0;
            while g.try_send(0, Class::Sos, 10) {
                n += 1;
                assert!(n < 10_000);
            }
            n
        };
        let eu = count(Gate::default_eu868(9, 0));
        let us = count(Gate::default_us915(9, 125_000, 0));
        assert!(us >= 9 * eu && us <= 11 * eu, "{us} vs {eu}");
    }

    #[test]
    fn us_long_fast_breaks_the_dwell_limit_and_dts_does_not() {
        let (sf, bw) = US_LONG_FAST;
        assert!(airtime_ms_bw(10 + MESH_OVERHEAD, sf, bw) > MAX_DWELL_MS); // SOS, about 412 ms
        assert!(airtime_ms_bw(24 + MESH_OVERHEAD, sf, bw) > MAX_DWELL_MS); // chat, about 494 ms
        let mut g = Gate::default_us915(sf, bw, 0);
        assert!(!g.try_send(0, Class::Sos, 10)); // refused, even with a full budget

        let (sf, bw) = US_DTS_500;
        assert!(airtime_ms_bw(24 + MESH_OVERHEAD, sf, bw) < MAX_DWELL_MS);
        let mut g = Gate::default_us915(sf, bw, 0);
        assert!(g.try_send(0, Class::Sos, 10));
        assert!(g.try_send(0, Class::Chat, 24));
    }

    #[test]
    fn a_smaller_overhead_means_more_packets_per_budget() {
        let count = |mut g: Gate| {
            let mut n = 0;
            while g.try_send(0, Class::Sos, 10) {
                n += 1;
            }
            n
        };
        let meshtastic = count(Gate::default_eu868(9, 0));
        let meshcore = count(Gate::default_eu868(9, 0).with_link(MESHCORE_OVERHEAD, 125_000));
        assert!(meshcore > meshtastic, "{meshcore} vs {meshtastic}");
    }

    #[test]
    fn only_short_text_sos_and_ack_go_to_lora() {
        assert_eq!(class_for(3, 10, 24), Some(Class::Sos));
        assert_eq!(class_for(2, 4, 24), Some(Class::Ack));
        assert_eq!(class_for(1, 24, 24), Some(Class::Chat));
        assert_eq!(class_for(1, 25, 24), None); // too long for chat
        assert_eq!(class_for(8, 6000, 24), None); // voice note
        assert_eq!(class_for(4, 700, 24), None); // INV gossip
        assert_eq!(class_for(5, 350, 24), None); // REQ gossip
        assert_eq!(class_for(0, 0, 24), None); // hello
    }

    #[test]
    fn chat_runs_out_first_and_sos_survives() {
        let mut g = Gate::default_eu868(9, 0);
        let mut chat = 0;
        while g.try_send(0, Class::Chat, 24) {
            chat += 1;
            assert!(chat < 100);
        }
        assert!(chat >= 5 && chat <= 20, "chat sent {chat}");
        assert!(g.try_send(0, Class::Sos, 10)); // SOS is unaffected
    }

    #[test]
    fn sos_keeps_its_own_reserve_while_chat_is_saturated() {
        let mut g = Gate::default_eu868(9, 0);
        while g.try_send(0, Class::Chat, 24) {}
        let mut sos = 0;
        while g.try_send(0, Class::Sos, 10) {
            sos += 1;
            assert!(sos < 1000);
        }
        assert!(sos >= 10, "only {sos} SOS beacons after chat used its whole share");
    }

    #[test]
    fn sos_borrows_then_the_budget_really_runs_out() {
        let mut g = Gate::default_eu868(9, 0);
        let mut sent = 0;
        while g.try_send(0, Class::Sos, 10) {
            sent += 1;
            assert!(sent < 1000);
        }
        // own share alone is ~1.8 s of airtime; borrowing from idle classes adds the rest
        assert!(sent >= 20 && sent <= 70, "sos sent {sent}");
        assert!(!g.try_send(0, Class::Ack, 4)); // others were drained by the borrowing
    }

    #[test]
    fn budget_comes_back_over_time() {
        let mut g = Gate::default_eu868(9, 0);
        while g.try_send(0, Class::Sos, 10) {}
        assert!(!g.try_send(1_000, Class::Sos, 10)); // one second earns almost nothing
        assert!(g.try_send(3_600_000, Class::Sos, 10)); // an hour later it is back
    }

    #[test]
    fn a_clock_that_goes_backwards_does_not_panic() {
        let mut g = Gate::default_eu868(9, 10_000);
        assert!(g.try_send(5_000, Class::Sos, 10));
    }
}
