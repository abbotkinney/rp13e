"""Structural validation for Oscar decision evidence.

This module does NOT verify signatures, provide durable nonce replay protection,
or grant authority. Production callers must perform those checks with the
configured trust store and durable replay service before accepting a decision.
"""
import re

SCHEMA = "oscar-rlink-decision/1"
DECISIONS = frozenset({"OK", "DEFER", "REFUSE"})
HEX_32_128 = re.compile(r"^[a-f0-9]{32,128}$")
HEX_64 = re.compile(r"^[a-f0-9]{64}$")
REQUIRED = frozenset({
    "schema", "request_id", "subject_key_fingerprint", "nonce",
    "policy_digest", "policy_version", "hr_evidence_digest",
    "requested_scopes", "decision", "reason_codes", "issued_at",
    "expires_at", "signature", "signing_key_id",
})


def validate_decision_shape(decision, *, now, max_lifetime=300, expected=None):
    """Return structural/binding errors; an empty list is NOT trust.

    expected may bind request_id, subject_key_fingerprint, policy_digest,
    policy_version, hr_evidence_digest and requested_scopes to the request.
    Signature and replay checks are intentionally external.
    """
    errors = []
    if not isinstance(decision, dict):
        return ["decision must be an object"]
    if set(decision) != REQUIRED:
        missing = sorted(REQUIRED - set(decision))
        extra = sorted(set(decision) - REQUIRED)
        if missing:
            errors.append("missing fields: " + ",".join(missing))
        if extra:
            errors.append("unknown fields: " + ",".join(extra))
    if decision.get("schema") != SCHEMA:
        errors.append("unsupported schema")
    if decision.get("decision") not in DECISIONS:
        errors.append("decision must be OK, DEFER, or REFUSE")

    for field in ("request_id", "policy_version", "signing_key_id", "signature"):
        value = decision.get(field)
        if not isinstance(value, str) or not value or len(value) > 512:
            errors.append(field + " must be a non-empty bounded string")
    value = decision.get("subject_key_fingerprint")
    if not isinstance(value, str) or not HEX_32_128.fullmatch(value):
        errors.append("subject_key_fingerprint must be lowercase hex (32..128 chars)")
    for field in ("policy_digest", "hr_evidence_digest"):
        value = decision.get(field)
        if not isinstance(value, str) or not HEX_64.fullmatch(value):
            errors.append(field + " must be a lowercase SHA-256 digest")

    nonce = decision.get("nonce")
    if not isinstance(nonce, str) or not 16 <= len(nonce) <= 256:
        errors.append("nonce must be a bounded challenge value")

    scopes = decision.get("requested_scopes")
    if (not isinstance(scopes, list) or len(scopes) > 32
            or any(not isinstance(x, str) or not x or len(x) > 128 for x in scopes)
            or len(set(scopes)) != len(scopes)):
        errors.append("requested_scopes must contain at most 32 unique bounded strings")

    reasons = decision.get("reason_codes")
    if (not isinstance(reasons, list) or len(reasons) > 32
            or any(not isinstance(x, str) or not x or len(x) > 128 for x in reasons)):
        errors.append("reason_codes must contain at most 32 bounded strings")

    issued = decision.get("issued_at")
    expires = decision.get("expires_at")
    if (isinstance(issued, bool) or not isinstance(issued, int) or issued < 0
            or isinstance(expires, bool) or not isinstance(expires, int) or expires < 0):
        errors.append("issued_at and expires_at must be non-negative integer timestamps")
    else:
        if expires <= issued:
            errors.append("expires_at must be later than issued_at")
        if expires - issued > max_lifetime:
            errors.append("decision lifetime exceeds policy maximum")
        if issued > now:
            errors.append("decision issued in the future")
        if now >= expires:
            errors.append("decision expired")

    if expected is not None:
        for field in ("request_id", "subject_key_fingerprint", "policy_digest",
                      "policy_version", "hr_evidence_digest", "requested_scopes"):
            if field in expected and decision.get(field) != expected[field]:
                errors.append(field + " does not match the pending request")
    return errors
