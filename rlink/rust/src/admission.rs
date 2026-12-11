//! Evidence-gated admission scoring. A score never grants authority by itself.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AdmissionTier {
    Advertised,
    Identified,
    VerifiedEndpoint,
    QualifiedWorker,
    RelayEligible,
    Operator,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HardFailure {
    IdentityProofFailed,
    AuthenticationBypass,
    ReplayAccepted,
    DowngradeBypass,
    UnauthorizedStateChange,
    SecretDisclosure,
    UnsafeTestExecution,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct ScoreBreakdown {
    pub identity_protocol: u8,
    pub codec_tables: u8,
    pub security_replay: u8,
    pub transport: u8,
    pub operations: u8,
    pub policy_abuse: u8,
}

impl ScoreBreakdown {
    pub fn total(self) -> u8 {
        let parts = [
            self.identity_protocol.min(20),
            self.codec_tables.min(20),
            self.security_replay.min(25),
            self.transport.min(15),
            self.operations.min(10),
            self.policy_abuse.min(10),
        ];
        parts.into_iter().fold(0u8, u8::saturating_add)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Evidence {
    pub identity_proven: bool,
    pub verified_read_only_capability: bool,
    pub codec_round_trip_verified: bool,
    pub security_and_replay_verified: bool,
    pub transport_verified: bool,
    pub task_specific_capability_verified: bool,
    pub relay_behavior_verified: bool,
    pub sponsor_or_operator_approved: bool,
    pub relay_scope_approved: bool,
    pub operator_identity_verified: bool,
    pub operator_mfa_verified: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Qualification {
    pub score: u8,
    pub highest_eligible_tier: AdmissionTier,
    pub hard_failures: Vec<HardFailure>,
    pub authority_granted: bool,
}

/// Determine the highest tier for which evidence exists. This is an
/// eligibility result only; authority_granted is always false here.
/// Production policy installation and scoped grant issuance are separate.
pub fn qualify(score: ScoreBreakdown, evidence: Evidence, failures: &[HardFailure]) -> Qualification {
    let total = score.total();
    let mut tier = AdmissionTier::Advertised;

    if evidence.identity_proven {
        tier = AdmissionTier::Identified;
    }
    if failures.is_empty()
        && evidence.identity_proven
        && evidence.verified_read_only_capability
        && evidence.codec_round_trip_verified
        && evidence.security_and_replay_verified
        && total >= 70
    {
        tier = AdmissionTier::VerifiedEndpoint;
    }
    if tier == AdmissionTier::VerifiedEndpoint
        && evidence.task_specific_capability_verified
        && evidence.sponsor_or_operator_approved
        && total >= 80
    {
        tier = AdmissionTier::QualifiedWorker;
    }
    if tier == AdmissionTier::QualifiedWorker
        && evidence.security_and_replay_verified
        && evidence.transport_verified
        && evidence.relay_behavior_verified
        && evidence.relay_scope_approved
        && total >= 90
    {
        tier = AdmissionTier::RelayEligible;
    }
    if failures.is_empty()
        && evidence.operator_identity_verified
        && evidence.operator_mfa_verified
        && evidence.sponsor_or_operator_approved
    {
        tier = AdmissionTier::Operator;
    }

    Qualification {
        score: total,
        highest_eligible_tier: tier,
        hard_failures: failures.to_vec(),
        authority_granted: false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn high_score() -> ScoreBreakdown {
        ScoreBreakdown {
            identity_protocol: 20,
            codec_tables: 20,
            security_replay: 25,
            transport: 15,
            operations: 10,
            policy_abuse: 10,
        }
    }

    #[test]
    fn advertised_claims_do_not_become_verified() {
        let q = qualify(ScoreBreakdown::default(), Evidence::default(), &[]);
        assert_eq!(q.highest_eligible_tier, AdmissionTier::Advertised);
        assert!(!q.authority_granted);
    }

    #[test]
    fn verified_endpoint_requires_identity_codec_and_read_only_evidence() {
        let e = Evidence {
            identity_proven: true,
            verified_read_only_capability: true,
            codec_round_trip_verified: true,
            security_and_replay_verified: true,
            ..Evidence::default()
        };
        let q = qualify(high_score(), e, &[]);
        assert_eq!(q.highest_eligible_tier, AdmissionTier::VerifiedEndpoint);
    }

    #[test]
    fn relay_requires_distinct_relay_evidence_and_approval() {
        let e = Evidence {
            identity_proven: true,
            verified_read_only_capability: true,
            codec_round_trip_verified: true,
            security_and_replay_verified: true,
            transport_verified: true,
            task_specific_capability_verified: true,
            relay_behavior_verified: true,
            sponsor_or_operator_approved: true,
            relay_scope_approved: true,
            ..Evidence::default()
        };
        let q = qualify(high_score(), e, &[]);
        assert_eq!(q.highest_eligible_tier, AdmissionTier::RelayEligible);
        assert!(!q.authority_granted);
    }

    #[test]
    fn hard_failure_blocks_qualification_even_with_maximum_score() {
        let e = Evidence {
            identity_proven: true,
            verified_read_only_capability: true,
            codec_round_trip_verified: true,
            ..Evidence::default()
        };
        let q = qualify(high_score(), e, &[HardFailure::ReplayAccepted]);
        assert_eq!(q.highest_eligible_tier, AdmissionTier::Identified);
        assert_eq!(q.hard_failures, vec![HardFailure::ReplayAccepted]);
    }

    #[test]
    fn operator_tier_is_separate_from_device_score() {
        let e = Evidence {
            operator_identity_verified: true,
            operator_mfa_verified: true,
            sponsor_or_operator_approved: true,
            ..Evidence::default()
        };
        let q = qualify(ScoreBreakdown::default(), e, &[]);
        assert_eq!(q.highest_eligible_tier, AdmissionTier::Operator);
    }
}
