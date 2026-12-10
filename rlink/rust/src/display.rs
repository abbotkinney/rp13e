//! Optional node status display contract. Displays never participate in trust.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum QualificationState {
    Advertised,
    Identified,
    Quarantined,
    Verified,
    Worker,
    RelayEligible,
    Revoked,
    Expired,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LinkState {
    Offline,
    Discovering,
    Connected,
    Transmitting,
    Receiving,
    Degraded,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AlertKind {
    AuthenticationFailure,
    ReplayRejected,
    EnrollmentPending,
    EnrollmentDenied,
    QueuePressure,
    RouteWarning,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DisplayEvent {
    Identity { short_node_label: String },
    Qualification { state: QualificationState, stale_after_ms: u64 },
    Link { state: LinkState, peer_count: u16 },
    Alert { kind: AlertKind, active: bool },
    Battery { percent: u8 },
}

pub trait StatusDisplay {
    type Error;
    fn initialize(&mut self) -> Result<(), Self::Error>;
    fn render(&mut self, event: &DisplayEvent) -> Result<(), Self::Error>;
    fn sleep(&mut self) -> Result<(), Self::Error>;
    fn health(&self) -> bool;
}

/// No-op implementation used when no display is installed. Routing and
/// security code can depend on this interface without a hardware dependency.
#[derive(Debug, Default)]
pub struct NullDisplay;

impl StatusDisplay for NullDisplay {
    type Error = ();

    fn initialize(&mut self) -> Result<(), Self::Error> { Ok(()) }
    fn render(&mut self, _event: &DisplayEvent) -> Result<(), Self::Error> { Ok(()) }
    fn sleep(&mut self) -> Result<(), Self::Error> { Ok(()) }
    fn health(&self) -> bool { true }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn null_display_is_safe_and_independent() {
        let mut display = NullDisplay;
        assert!(display.initialize().is_ok());
        assert!(display.render(&DisplayEvent::Qualification {
            state: QualificationState::Quarantined,
            stale_after_ms: 10_000,
        }).is_ok());
        assert!(display.sleep().is_ok());
        assert!(display.health());
    }
}
