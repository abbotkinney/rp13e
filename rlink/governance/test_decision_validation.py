import unittest

from decision_validation import REQUIRED, validate_decision_shape


def valid():
    return {
        "schema": "oscar-rlink-decision/1",
        "request_id": "req-123",
        "subject_key_fingerprint": "a" * 64,
        "nonce": "n" * 32,
        "policy_digest": "b" * 64,
        "policy_version": "policy-v1",
        "hr_evidence_digest": "c" * 64,
        "requested_scopes": ["telemetry.read"],
        "decision": "OK",
        "reason_codes": ["evidence_sufficient"],
        "issued_at": 100,
        "expires_at": 200,
        "signature": "opaque-signature",
        "signing_key_id": "oscar-key-1",
    }


class DecisionValidationTests(unittest.TestCase):
    def test_valid_shape_is_not_a_cryptographic_approval(self):
        d = valid()
        self.assertEqual(set(d), REQUIRED)
        self.assertEqual(validate_decision_shape(d, now=150), [])

    def test_only_three_decision_values(self):
        for value in ("APPROVE", "GRANT", "ALLOW", "UNKNOWN"):
            d = valid()
            d["decision"] = value
            self.assertIn("decision must be OK, DEFER, or REFUSE",
                          validate_decision_shape(d, now=150))

    def test_expiry_future_and_max_lifetime_fail(self):
        d = valid()
        d["expires_at"] = 100
        self.assertTrue(validate_decision_shape(d, now=100))
        d = valid()
        d["issued_at"] = 151
        self.assertIn("decision issued in the future",
                      validate_decision_shape(d, now=150))
        d = valid()
        d["expires_at"] = 1000
        self.assertIn("decision lifetime exceeds policy maximum",
                      validate_decision_shape(d, now=150, max_lifetime=300))

    def test_request_binding_mismatch_fails(self):
        errors = validate_decision_shape(
            valid(), now=150,
            expected={"request_id": "different", "requested_scopes": ["radio.tx"]}
        )
        self.assertIn("request_id does not match the pending request", errors)
        self.assertIn("requested_scopes does not match the pending request", errors)

    def test_duplicate_scope_and_unknown_field_fail(self):
        d = valid()
        d["requested_scopes"] = ["telemetry.read", "telemetry.read"]
        d["authority_granted"] = True
        errors = validate_decision_shape(d, now=150)
        self.assertTrue(any("requested_scopes" in x for x in errors))
        self.assertTrue(any("unknown fields" in x for x in errors))

    def test_expired_decision_fails(self):
        self.assertIn("decision expired", validate_decision_shape(valid(), now=200))


if __name__ == "__main__":
    unittest.main()
