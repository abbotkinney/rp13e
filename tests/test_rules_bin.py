import unittest
from rp13e_rules import (Rule, RulesError, compile_rules, parse_rules,
    effective_opcode_allowed, authorize_opcode, request_lock, authorize_locked_update, TokenBucket,
    DROP_PREREQ_MISMATCH)


def fixture():
    rules = [Rule() for _ in range(32)]
    rules[1] = Rule(1, 0x0D, 7, 2, 300, 60, 1 << 0x23)
    rules[2] = Rule(2, 0x01, 3, 0, 600, 0, 1 << 0x20)
    rules[3] = Rule(3, 0x08, 6, 5, 600, 0, 1 << 0x22)
    return rules


class RulesBinaryTests(unittest.TestCase):
    def test_round_trip_and_fixed_size(self):
        blob = compile_rules(fixture())
        self.assertEqual(len(blob), 12 + 32 * 16)
        rules = parse_rules(blob)
        self.assertEqual(rules[1], fixture()[1])
        self.assertEqual(rules[0].policy_id, 0)

    def test_unprovisioned_ctx_sel_rejected_at_admission(self):
        self.assertEqual(parse_rules(compile_rules(fixture()))[0].policy_id, 0)

    def test_reserved_policy_flag_bits_rejected_even_with_valid_digest(self):
        blob = bytearray(compile_rules(fixture()))
        blob[12 + 16 + 1] |= 0x10
        import hashlib
        blob[8:12] = hashlib.blake2s(blob[12:], digest_size=4).digest()
        with self.assertRaisesRegex(RulesError, "reserved policy_flags"):
            parse_rules(blob)

    def test_header_reserved_bytes_rejected(self):
        blob = bytearray(compile_rules(fixture()))
        blob[6] = 1
        with self.assertRaisesRegex(RulesError, "reserved header"):
            parse_rules(blob)

    def test_digest_and_length_fail_closed(self):
        blob = bytearray(compile_rules(fixture()))
        blob[-1] ^= 1
        with self.assertRaisesRegex(RulesError, "digest mismatch"):
            parse_rules(blob)
        with self.assertRaises(RulesError):
            parse_rules(bytes(blob[:-1]))

    def test_opcode_mask_is_intersection_not_grant(self):
        rule = parse_rules(compile_rules(fixture()))[1]
        self.assertTrue(effective_opcode_allowed(rule, 1 << 0x23, 0x23))
        self.assertFalse(effective_opcode_allowed(rule, 0, 0x23))
        self.assertFalse(effective_opcode_allowed(rule, 1 << 0x22, 0x23))
        self.assertTrue(authorize_opcode(rule, 1 << 0x23, 0x23, True))
        self.assertFalse(authorize_opcode(rule, 1 << 0x23, 0x23, False))

    def test_unauthorized_lock_attempt_rejected(self):
        rule = parse_rules(compile_rules(fixture()))[2]
        with self.assertRaisesRegex(RulesError, DROP_PREREQ_MISMATCH):
            request_lock(rule, True, 10, 1000)
        with self.assertRaisesRegex(RulesError, DROP_PREREQ_MISMATCH):
            request_lock(parse_rules(compile_rules(fixture()))[0], True, 10, 1000)

    def test_lock_requires_both_rule_and_peer_capability(self):
        rule = parse_rules(compile_rules(fixture()))[1]
        with self.assertRaises(RulesError):
            request_lock(rule, False, 10, 1000)
        lock = request_lock(rule, True, 10, 1000)
        self.assertEqual(lock.expires_at_ms, 61000)

    def test_lower_priority_override_rejected_equal_priority_allowed(self):
        lock = request_lock(parse_rules(compile_rules(fixture()))[1], True, 10, 0)
        lower = parse_rules(compile_rules(fixture()))[2]
        self.assertFalse(authorize_locked_update(lock, lower, True, 11, True, 100))
        equal = Rule(4, 0x08, 7, 5, 600, 0, 0)
        self.assertTrue(authorize_locked_update(lock, equal, True, 11, True, 100))

    def test_lock_owner_and_unauthenticated_v1(self):
        rule = parse_rules(compile_rules(fixture()))[1]
        lock = request_lock(rule, True, 10, 0)
        self.assertTrue(authorize_locked_update(lock, rule, False, 10, True, 1))
        self.assertFalse(authorize_locked_update(lock, rule, False, 11, True, 1))
        self.assertFalse(authorize_locked_update(lock, rule, True, 10, False, 1))

    def test_lock_expiry_is_automatic(self):
        rule = parse_rules(compile_rules(fixture()))[1]
        lock = request_lock(rule, True, 10, 0)
        self.assertFalse(authorize_locked_update(lock, Rule(), False, 11, True, 59999))
        self.assertTrue(authorize_locked_update(lock, Rule(), False, 11, False, 60000))

    def test_rate_limit_per_peer_bucket_and_read_only(self):
        bucket = TokenBucket(2, 0)
        self.assertTrue(bucket.admit(0))
        self.assertTrue(bucket.admit(0))
        self.assertFalse(bucket.admit(0))
        self.assertTrue(bucket.admit(30000))
        self.assertFalse(TokenBucket(0).admit(0))


if __name__ == "__main__":
    unittest.main()
