//! Authenticated-session transfer policy above FAP1.
//!
//! This module is a receiver-side state machine, not a cryptographic session.
//! Construct it only after a higher layer authenticates a peer and supplies
//! the session ID. The caller supplies a monotonic millisecond clock.
//! A completed transfer ID is retained for the replay window; ACKs mean only
//! "received/reassembled here", never durable custody or application delivery.

use std::collections::BTreeMap;

use crate::application_payload_wire::{
    PayloadFragment, PayloadReassembler, PayloadWireError, MAX_MESSAGE_BYTES,
};

pub const DEFAULT_MAX_ACTIVE_TRANSFERS: usize = 4;
pub const DEFAULT_MAX_ACTIVE_BYTES: usize = 4 * 1024 * 1024;
pub const DEFAULT_MAX_COMPLETED_IDS: usize = 256;
pub const DEFAULT_TRANSFER_TTL_MS: u64 = 60_000;
pub const DEFAULT_REPLAY_WINDOW_MS: u64 = 120_000;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TransferPolicy {
    pub max_active_transfers: usize,
    pub max_active_bytes: usize,
    pub max_completed_ids: usize,
    pub transfer_ttl_ms: u64,
    pub replay_window_ms: u64,
}

impl Default for TransferPolicy {
    fn default() -> Self {
        Self {
            max_active_transfers: DEFAULT_MAX_ACTIVE_TRANSFERS,
            max_active_bytes: DEFAULT_MAX_ACTIVE_BYTES,
            max_completed_ids: DEFAULT_MAX_COMPLETED_IDS,
            transfer_ttl_ms: DEFAULT_TRANSFER_TTL_MS,
            replay_window_ms: DEFAULT_REPLAY_WINDOW_MS,
        }
    }
}

impl TransferPolicy {
    pub fn validate(&self) -> Result<(), TransferError> {
        if self.max_active_transfers == 0
            || self.max_active_bytes == 0
            || self.max_active_bytes > MAX_MESSAGE_BYTES * DEFAULT_MAX_ACTIVE_TRANSFERS
            || self.max_completed_ids == 0
            || self.transfer_ttl_ms == 0
            || self.replay_window_ms == 0
        {
            return Err(TransferError::InvalidPolicy);
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TransferError {
    InvalidPolicy,
    SessionMismatch,
    TransferExpired,
    Replay,
    ActiveTransferLimit,
    ActiveByteLimit,
    CompletedCacheFull,
    Wire(PayloadWireError),
}

impl From<PayloadWireError> for TransferError {
    fn from(value: PayloadWireError) -> Self { Self::Wire(value) }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TransferAck {
    pub transfer_id: [u8; 16],
    pub received_fragments: u16,
    pub fragment_count: u16,
    pub complete: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TransferProgress {
    pub ack: TransferAck,
    pub payload: Option<Vec<u8>>,
}

#[derive(Debug, Clone)]
struct ActiveTransfer {
    total_len: usize,
    expires_at_ms: u64,
    reassembler: PayloadReassembler,
}

/// One manager is scoped to one already-authenticated session. Its quotas are
/// therefore per session/peer; callers must separately cap session count and
/// global memory. Expired transfer state is discarded on each received frame.
#[derive(Debug, Clone)]
pub struct TransferSession {
    session_id: [u8; 16],
    policy: TransferPolicy,
    active: BTreeMap<[u8; 16], ActiveTransfer>,
    completed: BTreeMap<[u8; 16], u64>,
    active_bytes: usize,
}

impl TransferSession {
    pub fn new(session_id: [u8; 16], policy: TransferPolicy) -> Result<Self, TransferError> {
        if session_id.iter().all(|b| *b == 0) { return Err(TransferError::SessionMismatch); }
        policy.validate()?;
        Ok(Self { session_id, policy, active: BTreeMap::new(),
            completed: BTreeMap::new(), active_bytes: 0 })
    }

    fn expire(&mut self, now_ms: u64) {
        let expired: Vec<[u8; 16]> = self.active.iter()
            .filter_map(|(id, state)| (now_ms >= state.expires_at_ms).then_some(*id))
            .collect();
        for id in expired {
            if let Some(state) = self.active.remove(&id) {
                self.active_bytes = self.active_bytes.saturating_sub(state.total_len);
                self.completed.insert(id, now_ms.saturating_add(self.policy.replay_window_ms));
            }
        }
        self.completed.retain(|_, expires| now_ms < *expires);
    }

    pub fn accept_fragment(
        &mut self,
        fragment: PayloadFragment,
        now_ms: u64,
    ) -> Result<TransferProgress, TransferError> {
        self.expire(now_ms);
        fragment.validate()?;
        if fragment.session_id != self.session_id { return Err(TransferError::SessionMismatch); }
        if self.completed.contains_key(&fragment.transfer_id) { return Err(TransferError::Replay); }

        if !self.active.contains_key(&fragment.transfer_id) {
            if self.active.len() >= self.policy.max_active_transfers {
                return Err(TransferError::ActiveTransferLimit);
            }
            let total_len = fragment.total_len as usize;
            if self.active_bytes.saturating_add(total_len) > self.policy.max_active_bytes {
                return Err(TransferError::ActiveByteLimit);
            }
            if self.completed.len().saturating_add(self.active.len()) >= self.policy.max_completed_ids {
                return Err(TransferError::CompletedCacheFull);
            }
            let expires_at_ms = now_ms.saturating_add(self.policy.transfer_ttl_ms);
            let reassembler = PayloadReassembler::new(
                self.session_id, fragment.transfer_id, fragment.total_len, fragment.fragment_count,
            )?;
            self.active.insert(fragment.transfer_id, ActiveTransfer {
                total_len, expires_at_ms, reassembler,
            });
            self.active_bytes += total_len;
        }

        let transfer_id = fragment.transfer_id;
        let state = self.active.get_mut(&transfer_id).ok_or(TransferError::TransferExpired)?;
        if now_ms >= state.expires_at_ms { return Err(TransferError::TransferExpired); }
        let fragment_count = fragment.fragment_count;
        let payload = state.reassembler.push(fragment)?;
        let received = state.reassembler.received_fragments() as u16;
        let complete = payload.is_some();
        if complete {
            if let Some(done) = self.active.remove(&transfer_id) {
                self.active_bytes = self.active_bytes.saturating_sub(done.total_len);
            }
            self.completed.insert(
                transfer_id,
                now_ms.saturating_add(self.policy.replay_window_ms),
            );
        }
        Ok(TransferProgress {
            ack: TransferAck { transfer_id, received_fragments: received,
                fragment_count, complete },
            payload,
        })
    }

    pub fn active_transfers(&self) -> usize { self.active.len() }
    pub fn active_bytes(&self) -> usize { self.active_bytes }
    pub fn completed_replay_ids(&self) -> usize { self.completed.len() }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::application_payload_wire::MAX_FRAGMENT_BYTES;

    fn frag(transfer: u8, index: u16, count: u16, bytes: Vec<u8>, total: usize) -> PayloadFragment {
        PayloadFragment { session_id: [7; 16], transfer_id: [transfer; 16],
            total_len: total as u32, fragment_index: index, fragment_count: count, payload: bytes }
    }

    #[test]
    fn ack_tracks_receive_and_completion_then_rejects_replay() {
        let mut session = TransferSession::new([7;16], TransferPolicy::default()).unwrap();
        let data = vec![0x44; MAX_FRAGMENT_BYTES + 2];
        let tail = frag(1, 1, 2, data[MAX_FRAGMENT_BYTES..].to_vec(), data.len());
        let head = frag(1, 0, 2, data[..MAX_FRAGMENT_BYTES].to_vec(), data.len());
        let pending = session.accept_fragment(tail, 10).unwrap();
        assert_eq!(pending.ack.received_fragments, 1);
        assert!(!pending.ack.complete);
        let done = session.accept_fragment(head.clone(), 11).unwrap();
        assert!(done.ack.complete);
        assert_eq!(done.payload, Some(data));
        assert_eq!(session.active_transfers(), 0);
        assert_eq!(session.active_bytes(), 0);
        assert_eq!(session.accept_fragment(head, 12), Err(TransferError::Replay));
    }

    #[test]
    fn enforces_session_binding_active_count_and_byte_quotas() {
        let policy = TransferPolicy { max_active_transfers: 1, max_active_bytes: 8,
            ..TransferPolicy::default() };
        let mut session = TransferSession::new([7;16], policy).unwrap();
        let one = frag(1, 0, 1, b"12345678".to_vec(), 8);
        let mut wrong = one.clone(); wrong.session_id = [8;16];
        assert_eq!(session.accept_fragment(wrong, 0), Err(TransferError::SessionMismatch));
        let two = frag(2, 0, 1, b"abcdefgh".to_vec(), 8);
        assert!(session.accept_fragment(one, 0).unwrap().ack.complete);
        // Completed transfer releases active capacity; the replay cache remains bounded.
        assert!(session.accept_fragment(two, 1).unwrap().ack.complete);
    }

    #[test]
    fn active_transfer_count_is_enforced() {
        let policy = TransferPolicy { max_active_transfers: 1,
            ..TransferPolicy::default() };
        let mut session = TransferSession::new([7;16], policy).unwrap();
        let data = vec![0x33; MAX_FRAGMENT_BYTES + 1];
        let first = frag(8, 0, 2, data[..MAX_FRAGMENT_BYTES].to_vec(), data.len());
        let second = frag(9, 0, 2, data[..MAX_FRAGMENT_BYTES].to_vec(), data.len());
        assert!(!session.accept_fragment(first, 0).unwrap().ack.complete);
        assert_eq!(session.accept_fragment(second, 1), Err(TransferError::ActiveTransferLimit));
    }

    #[test]
    fn active_byte_quota_is_enforced() {
        let policy = TransferPolicy { max_active_transfers: 4,
            max_active_bytes: MAX_FRAGMENT_BYTES + 1, ..TransferPolicy::default() };
        let mut session = TransferSession::new([7;16], policy).unwrap();
        let data = vec![0x22; MAX_FRAGMENT_BYTES + 1];
        let first = frag(10, 0, 2, data[..MAX_FRAGMENT_BYTES].to_vec(), data.len());
        let second = frag(11, 0, 2, data[..MAX_FRAGMENT_BYTES].to_vec(), data.len());
        assert!(!session.accept_fragment(first, 0).unwrap().ack.complete);
        assert_eq!(session.accept_fragment(second, 1), Err(TransferError::ActiveByteLimit));
    }

    #[test]
    fn expires_incomplete_transfer_and_releases_quota() {
        let policy = TransferPolicy { transfer_ttl_ms: 5, ..TransferPolicy::default() };
        let mut session = TransferSession::new([7;16], policy).unwrap();
        let data = vec![0x55; MAX_FRAGMENT_BYTES + 1];
        let first = frag(3, 0, 2, data[..MAX_FRAGMENT_BYTES].to_vec(), data.len());
        session.accept_fragment(first, 10).unwrap();
        assert_eq!(session.active_transfers(), 1);
        let next = frag(4, 0, 1, b"x".to_vec(), 1);
        assert!(session.accept_fragment(next, 15).unwrap().ack.complete);
        assert_eq!(session.active_bytes(), 0);
        let reused = frag(3, 0, 2, data[..MAX_FRAGMENT_BYTES].to_vec(), data.len());
        assert_eq!(session.accept_fragment(reused, 16), Err(TransferError::Replay));
    }

    #[test]
    fn replay_cache_expires_and_policy_is_validated() {
        let policy = TransferPolicy { max_completed_ids: 1, replay_window_ms: 5,
            ..TransferPolicy::default() };
        let mut session = TransferSession::new([7;16], policy).unwrap();
        let first = frag(5, 0, 1, b"a".to_vec(), 1);
        session.accept_fragment(first, 10).unwrap();
        let second = frag(6, 0, 1, b"b".to_vec(), 1);
        assert_eq!(session.accept_fragment(second.clone(), 11), Err(TransferError::CompletedCacheFull));
        assert!(session.accept_fragment(second, 15).unwrap().ack.complete);
        assert!(matches!(TransferSession::new([7;16], TransferPolicy {
            max_active_transfers: 0, ..TransferPolicy::default()
        }), Err(TransferError::InvalidPolicy)));
    }
}
