//! RP13E federation runtime primitives, milestone CHIRP 0.2.
//!
//! This crate defines validated domain records and canonical versioned wire
//! codecs for CHIRP, DSC2, RREF, EVD1, and APF1. It does not grant authority,
//! issue credentials/credits,
//! perform cryptography, or control transports. Callers must authenticate
//! issuers and bind these records to an authenticated session.

use std::collections::BTreeMap;

pub mod wire;
pub mod descriptor_wire;
pub mod evidence_adapter_wire;
pub mod application_payload_wire;
pub mod transfer_session;
pub mod transport_conformance;
pub mod transport_segmentation;

pub const CHIRP_SCHEMA_VERSION: u16 = 2;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct Id(pub [u8; 16]);

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ChirpKind { Advertise, HandshakeRequest, HandshakeResponse, DescriptorQuery, DescriptorReply, RightsNotice, StandingNotice }

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ChirpRecord {
    pub schema_version: u16,
    pub kind: ChirpKind,
    pub context_id: Id,
    pub sender_node: Id,
    pub target_node: Option<Id>,
    pub nonce: [u8; 16],
    pub dictionary_epoch: u32,
    pub issued_at_ms: u64,
    pub expires_at_ms: u64,
    pub descriptor_refs: Vec<Id>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ValidationError {
    UnsupportedVersion,
    ZeroNonce,
    InvalidLifetime,
    Expired,
    FutureIssued,
    EmptyIdentifier,
    MissingContentDigest,
    InvalidDescriptorLifetime,
    RevokedDescriptor,
    StaleReference,
    UnknownReference,
    ContextMismatch,
    EpochMismatch,
    RevokedReference,
    DuplicateReference,
    PacketTooLarge,
    NoPath,
    ContactUnavailable,
    InvalidProfile,
}

impl ChirpRecord {
    pub fn validate(&self, now_ms: u64, max_lifetime_ms: u64) -> Result<(), ValidationError> {
        if self.schema_version != CHIRP_SCHEMA_VERSION { return Err(ValidationError::UnsupportedVersion); }
        if self.nonce.iter().all(|b| *b == 0) { return Err(ValidationError::ZeroNonce); }
        if self.expires_at_ms <= self.issued_at_ms || self.expires_at_ms - self.issued_at_ms > max_lifetime_ms {
            return Err(ValidationError::InvalidLifetime);
        }
        if now_ms >= self.expires_at_ms { return Err(ValidationError::Expired); }
        if self.issued_at_ms > now_ms { return Err(ValidationError::FutureIssued); }
        if self.context_id.0.iter().all(|b| *b == 0) || self.sender_node.0.iter().all(|b| *b == 0)
            || self.target_node.map(|id| id.0.iter().all(|b| *b == 0)).unwrap_or(false)
            || self.descriptor_refs.iter().any(|id| id.0.iter().all(|b| *b == 0)) {
            return Err(ValidationError::EmptyIdentifier);
        }
        if self.descriptor_refs.len() > 16 { return Err(ValidationError::PacketTooLarge); }
        let mut refs = self.descriptor_refs.clone();
        refs.sort_unstable();
        refs.dedup();
        if refs.len() != self.descriptor_refs.len() { return Err(ValidationError::DuplicateReference); }
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum IdentityKind { Node, Device, Interface, Service, Point, Content, Issuer }

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct IdentityDescriptor {
    pub id: Id,
    pub kind: IdentityKind,
    pub subject_node: Id,
    pub issuer: Id,
    pub version: u32,
    /// Content identity is a digest; a locator is only a retrieval hint.
    pub content_digest: Option<[u8; 32]>,
    pub retrieval_locator: Option<String>,
    pub issued_at_ms: u64,
    pub expires_at_ms: u64,
    pub revoked: bool,
}

impl IdentityDescriptor {
    pub fn validate(&self, now_ms: u64) -> Result<(), ValidationError> {
        if self.id.0.iter().all(|b| *b == 0) || self.subject_node.0.iter().all(|b| *b == 0)
            || self.issuer.0.iter().all(|b| *b == 0) { return Err(ValidationError::EmptyIdentifier); }
        if self.revoked { return Err(ValidationError::RevokedDescriptor); }
        if self.issued_at_ms > now_ms { return Err(ValidationError::FutureIssued); }
        if self.kind == IdentityKind::Content && self.content_digest.is_none() {
            return Err(ValidationError::MissingContentDigest);
        }
        if self.retrieval_locator.as_ref().map(|s| s.is_empty() || s.len() > 1024).unwrap_or(false) {
            return Err(ValidationError::InvalidDescriptorLifetime);
        }
        if self.expires_at_ms <= self.issued_at_ms || now_ms >= self.expires_at_ms {
            return Err(ValidationError::InvalidDescriptorLifetime);
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum Relation { Parent, Previous, Next, ReplyTo, Callback, ReturnVia, Predecessor, Successor, Content, Manifest, CachedCopy, Supersedes, Revokes, EvidenceFor, RouteVia, PeerOf, IntroducedBy }

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ReverseReference {
    pub id: Id,
    pub relation: Relation,
    pub source: Id,
    pub target: Id,
    pub context_id: Id,
    pub dictionary_epoch: u32,
    pub issuer: Id,
    pub issued_at_ms: u64,
    pub expires_at_ms: u64,
    pub revoked: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ReferenceRegistry {
    entries: BTreeMap<Id, ReverseReference>,
    tombstones: BTreeMap<Id, u64>,
}

impl ReferenceRegistry {
    pub fn new() -> Self { Self { entries: BTreeMap::new(), tombstones: BTreeMap::new() } }

    pub fn insert(&mut self, reference: ReverseReference) -> Result<(), ValidationError> {
        if reference.id.0.iter().all(|b| *b == 0) || reference.source.0.iter().all(|b| *b == 0)
            || reference.target.0.iter().all(|b| *b == 0) || reference.context_id.0.iter().all(|b| *b == 0)
            || reference.issuer.0.iter().all(|b| *b == 0) {
            return Err(ValidationError::EmptyIdentifier);
        }
        if reference.expires_at_ms <= reference.issued_at_ms { return Err(ValidationError::InvalidLifetime); }
        if reference.revoked { return Err(ValidationError::RevokedReference); }
        if self.tombstones.contains_key(&reference.id) { return Err(ValidationError::RevokedReference); }
        if self.entries.contains_key(&reference.id) { return Err(ValidationError::DuplicateReference); }
        self.entries.insert(reference.id, reference);
        Ok(())
    }

    pub fn revoke(&mut self, id: Id, at_ms: u64) {
        self.entries.remove(&id);
        self.tombstones.insert(id, at_ms);
    }

    pub fn resolve(&self, id: Id, context: Id, epoch: u32, now_ms: u64) -> Result<&ReverseReference, ValidationError> {
        if self.tombstones.contains_key(&id) { return Err(ValidationError::RevokedReference); }
        let entry = self.entries.get(&id).ok_or(ValidationError::UnknownReference)?;
        if entry.context_id != context { return Err(ValidationError::ContextMismatch); }
        if entry.dictionary_epoch != epoch { return Err(ValidationError::EpochMismatch); }
        if entry.revoked || now_ms >= entry.expires_at_ms { return Err(ValidationError::StaleReference); }
        Ok(entry)
    }
}

impl Default for ReferenceRegistry { fn default() -> Self { Self::new() } }

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AdapterProfileV1 {
    pub adapter_id: Id,
    pub transport_kind: u16,
    pub max_frame_bytes: u32,
    pub max_application_payload_bytes: u32,
    pub fragmentation: bool,
    pub reassembly: bool,
    pub max_reassembly_bytes: u32,
    pub link_ack: bool,
    pub link_retry: bool,
    pub duplicate_filter: bool,
    pub streaming: bool,
}

impl AdapterProfileV1 {
    pub fn validate(&self) -> Result<(), ValidationError> {
        if self.adapter_id.0.iter().all(|b| *b == 0) || self.max_frame_bytes == 0
            || self.max_application_payload_bytes == 0 || self.max_application_payload_bytes > self.max_frame_bytes {
            return Err(ValidationError::InvalidProfile);
        }
        if self.reassembly && (!self.fragmentation || self.max_reassembly_bytes == 0) {
            return Err(ValidationError::InvalidProfile);
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ContactWindow { pub opens_at_ms: u64, pub closes_at_ms: u64 }

impl ContactWindow {
    pub fn contains(&self, now_ms: u64) -> bool { self.opens_at_ms <= now_ms && now_ms < self.closes_at_ms }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PathSegment {
    pub adapter: AdapterProfileV1,
    pub contact: Option<ContactWindow>,
    pub estimated_cost: u64,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PathCandidate { pub path_id: Id, pub segments: Vec<PathSegment> }

impl PathCandidate {
    /// Conservative end-to-end unfragmented ceiling: minimum application
    /// payload across all segments. Does not subtract overhead twice; each
    /// adapter profile must report its already-derived application ceiling.
    pub fn effective_payload_ceiling(&self) -> Result<u32, ValidationError> {
        if self.segments.is_empty() { return Err(ValidationError::NoPath); }
        let mut ceiling = u32::MAX;
        for segment in &self.segments {
            segment.adapter.validate()?;
            ceiling = ceiling.min(segment.adapter.max_application_payload_bytes);
        }
        Ok(ceiling)
    }

    pub fn is_available_at(&self, now_ms: u64) -> bool {
        !self.segments.is_empty() && self.segments.iter().all(|s| s.contact.map(|c| c.contains(now_ms)).unwrap_or(true))
    }

    pub fn cost(&self) -> u64 {
        self.segments.iter().fold(0u64, |sum, s| sum.saturating_add(s.estimated_cost))
    }
}

pub fn select_path(paths: &[PathCandidate], now_ms: u64, payload_bytes: u32) -> Result<&PathCandidate, ValidationError> {
    paths.iter()
        .filter(|p| p.is_available_at(now_ms))
        .filter(|p| p.effective_payload_ceiling().map(|n| payload_bytes <= n).unwrap_or(false))
        .min_by_key(|p| (p.cost(), p.path_id))
        .ok_or(if paths.iter().any(|p| p.effective_payload_ceiling().map(|n| payload_bytes <= n).unwrap_or(false)) {
            ValidationError::ContactUnavailable
        } else { ValidationError::PacketTooLarge })
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum EvidenceLevel { SelfClaim, NeighborReceipt, MultiRelay, DestinationReceipt, IndependentlyVerifiable }

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ContributionEvidence {
    pub event_id: Id,
    pub task_id: Id,
    pub content_digest: [u8; 32],
    pub subject: Id,
    pub verifier: Id,
    pub level: EvidenceLevel,
    pub policy_version: u32,
    pub observed_at_ms: u64,
    pub evidence_digest: [u8; 32],
}

/// Evidence is recorded as evidence only. This milestone deliberately has no
/// reward/credit issuance API and no global scalar reputation score.
pub fn validate_evidence(e: &ContributionEvidence) -> Result<(), ValidationError> {
    if e.event_id.0.iter().all(|b| *b == 0) || e.task_id.0.iter().all(|b| *b == 0)
        || e.subject.0.iter().all(|b| *b == 0) || e.verifier.0.iter().all(|b| *b == 0) {
        return Err(ValidationError::EmptyIdentifier);
    }
    if e.content_digest.iter().all(|b| *b == 0) || e.evidence_digest.iter().all(|b| *b == 0) {
        return Err(ValidationError::MissingContentDigest);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn id(n: u8) -> Id { let mut b = [0; 16]; b[15] = n; Id(b) }
    fn profile(n: u8, max: u32) -> AdapterProfileV1 {
        AdapterProfileV1 { adapter_id: id(n), transport_kind: n as u16, max_frame_bytes: max + 28,
            max_application_payload_bytes: max, fragmentation: false, reassembly: false,
            max_reassembly_bytes: 0, link_ack: false, link_retry: false, duplicate_filter: false, streaming: false }
    }

    #[test]
    fn chirp_is_bounded_versioned_and_nonce_bearing() {
        let c = ChirpRecord { schema_version: 2, kind: ChirpKind::Advertise, context_id: id(1), sender_node: id(2),
            target_node: None, nonce: [3; 16], dictionary_epoch: 4, issued_at_ms: 10, expires_at_ms: 100,
            descriptor_refs: vec![] };
        assert!(c.validate(20, 1000).is_ok());
        let mut replay_weak = c.clone(); replay_weak.nonce = [0; 16];
        assert_eq!(replay_weak.validate(20, 1000), Err(ValidationError::ZeroNonce));
        let mut too_long = c.clone(); too_long.expires_at_ms = 5000;
        assert_eq!(too_long.validate(20, 1000), Err(ValidationError::InvalidLifetime));
    }

    #[test]
    fn content_identity_requires_digest_not_just_locator() {
        let d = IdentityDescriptor { id:id(1), kind:IdentityKind::Content, subject_node:id(2), issuer:id(3),
            version:1, content_digest:None, retrieval_locator:Some("https://example.invalid/object".into()),
            issued_at_ms:1, expires_at_ms:100, revoked:false };
        assert_eq!(d.validate(2), Err(ValidationError::MissingContentDigest));
    }

    #[test]
    fn identity_descriptor_rejects_revoked_and_future_issued_records() {
        let base = IdentityDescriptor { id:id(1), kind:IdentityKind::Node, subject_node:id(2), issuer:id(3),
            version:1, content_digest:None, retrieval_locator:None, issued_at_ms:10, expires_at_ms:100,
            revoked:false };
        assert_eq!(base.validate(9), Err(ValidationError::FutureIssued));
        assert_eq!(IdentityDescriptor { revoked:true, ..base }.validate(20),
            Err(ValidationError::RevokedDescriptor));
    }

    #[test]
    fn reverse_reference_registry_rejects_revoked_records_at_insert() {
        let mut registry = ReferenceRegistry::new();
        let r = ReverseReference { id:id(1), relation:Relation::Next, source:id(2), target:id(3),
            context_id:id(4), dictionary_epoch:1, issuer:id(5), issued_at_ms:1, expires_at_ms:100,
            revoked:true };
        assert_eq!(registry.insert(r), Err(ValidationError::RevokedReference));
    }

    #[test]
    fn chirp_domain_validation_rejects_zero_optional_ids_and_duplicate_refs() {
        let base = ChirpRecord { schema_version:2, kind:ChirpKind::Advertise, context_id:id(1), sender_node:id(2),
            target_node:Some(id(3)), nonce:[4;16], dictionary_epoch:1, issued_at_ms:1, expires_at_ms:100,
            descriptor_refs:vec![id(5)] };
        assert!(base.validate(2, 1000).is_ok());
        assert_eq!(ChirpRecord { target_node:Some(Id([0;16])), ..base.clone() }.validate(2,1000),
            Err(ValidationError::EmptyIdentifier));
        assert_eq!(ChirpRecord { descriptor_refs:vec![id(5),id(5)], ..base }.validate(2,1000),
            Err(ValidationError::DuplicateReference));
    }

    #[test]
    fn reverse_reference_rejects_zero_context_id() {
        let mut registry = ReferenceRegistry::new();
        let r = ReverseReference { id:id(1), relation:Relation::Next, source:id(2), target:id(3),
            context_id:Id([0;16]), dictionary_epoch:1, issuer:id(4), issued_at_ms:1, expires_at_ms:100,
            revoked:false };
        assert_eq!(registry.insert(r), Err(ValidationError::EmptyIdentifier));
    }

    #[test]
    fn reverse_reference_rejects_wrong_context_epoch_and_tombstones() {
        let mut registry = ReferenceRegistry::new();
        let r = ReverseReference { id:id(1), relation:Relation::ReturnVia, source:id(2), target:id(3),
            context_id:id(4), dictionary_epoch:7, issuer:id(5), issued_at_ms:1, expires_at_ms:100, revoked:false };
        registry.insert(r).unwrap();
        assert_eq!(registry.resolve(id(1), id(9), 7, 2), Err(ValidationError::ContextMismatch));
        assert_eq!(registry.resolve(id(1), id(4), 8, 2), Err(ValidationError::EpochMismatch));
        assert!(registry.resolve(id(1), id(4), 7, 2).is_ok());
        assert_eq!(registry.insert(ReverseReference { id:id(1), relation:Relation::Next, source:id(2), target:id(3),
            context_id:id(4), dictionary_epoch:7, issuer:id(5), issued_at_ms:4, expires_at_ms:50, revoked:false }),
            Err(ValidationError::DuplicateReference));
        registry.revoke(id(1), 3);
        assert_eq!(registry.resolve(id(1), id(4), 7, 4), Err(ValidationError::RevokedReference));
        assert_eq!(registry.insert(ReverseReference { id:id(1), relation:Relation::Next, source:id(2), target:id(3),
            context_id:id(4), dictionary_epoch:7, issuer:id(5), issued_at_ms:4, expires_at_ms:50, revoked:false }),
            Err(ValidationError::RevokedReference));
    }

    #[test]
    fn path_ceiling_is_minimum_of_adapter_payloads() {
        let p = PathCandidate { path_id:id(1), segments:vec![
            PathSegment { adapter:profile(2,227), contact:None, estimated_cost:10 },
            PathSegment { adapter:profile(3,19), contact:None, estimated_cost:1 },
        ]};
        assert_eq!(p.effective_payload_ceiling().unwrap(), 19);
        assert_eq!(select_path(std::slice::from_ref(&p), 10, 20), Err(ValidationError::PacketTooLarge));
        assert_eq!(select_path(&[p], 10, 19).unwrap().path_id, id(1));
    }

    #[test]
    fn contact_plan_excludes_closed_windows_and_selects_alternate() {
        let closed = PathCandidate { path_id:id(1), segments:vec![PathSegment { adapter:profile(2,200),
            contact:Some(ContactWindow { opens_at_ms:20, closes_at_ms:30 }), estimated_cost:1 }]};
        let open = PathCandidate { path_id:id(2), segments:vec![PathSegment { adapter:profile(3,100),
            contact:Some(ContactWindow { opens_at_ms:0, closes_at_ms:50 }), estimated_cost:5 }]};
        assert_eq!(select_path(&[closed, open], 10, 80).unwrap().path_id, id(2));
    }

    #[test]
    fn evidence_validation_does_not_issue_credits() {
        let e = ContributionEvidence { event_id:id(1), task_id:id(2), content_digest:[3;32], subject:id(4),
            verifier:id(5), level:EvidenceLevel::DestinationReceipt, policy_version:1, observed_at_ms:10,
            evidence_digest:[6;32] };
        assert!(validate_evidence(&e).is_ok());
    }
}
