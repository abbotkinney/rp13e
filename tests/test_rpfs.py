import hashlib
import unittest

from rp13e_fsm import (
    APPLIED, DROP_ACTION_FAILED, DROP_OPCODE, DROP_PREREQ_MISMATCH,
    DROP_RATE_LIMITED, FsmError, NO_TRANSITION, BoundedFsmRuntime,
    Transition, compile_fsm, parse_fsm,
)
from rp13e_rules import BoardLock, Rule, TokenBucket

PRIMITIVES = {1}
VARIANTS = {0, 1, 128}

def fixture():
    return [
        Transition(0, 0x22, 1, 1, 1, 7),
        Transition(1, 0x80, 2, 0, 0, 0),
        Transition(2, 0x81, 3, 128, 0, 0),
    ]

def rule():
    return Rule(1, 0x01, 0, 5, 300, 0, 1 << 0x22)

class RpfsBinaryTests(unittest.TestCase):
    def test_round_trip_header_and_records(self):
        blob = compile_fsm(fixture(), primitive_ids=PRIMITIVES, installed_variants=VARIANTS)
        self.assertEqual(blob[:6], b"RPFS\x01\x00")
        self.assertEqual(int.from_bytes(blob[6:8], "big"), 3)
        self.assertEqual(len(blob), 12 + 3 * 8)
        self.assertEqual(parse_fsm(blob, primitive_ids=PRIMITIVES, installed_variants=VARIANTS), tuple(fixture()))

    def test_compiler_sorts_but_rejects_duplicate_keys(self):
        rows = [fixture()[1], fixture()[0]]
        parsed = parse_fsm(compile_fsm(rows, primitive_ids=PRIMITIVES, installed_variants=VARIANTS),
                           primitive_ids=PRIMITIVES, installed_variants=VARIANTS)
        self.assertEqual([t.key() for t in parsed], [(0, 0x22), (1, 0x80)])
        with self.assertRaisesRegex(FsmError, "duplicate"):
            compile_fsm([fixture()[0], fixture()[0]], primitive_ids=PRIMITIVES, installed_variants=VARIANTS)

    def test_parser_rejects_unsorted_duplicate_and_unknown_references(self):
        blob = bytearray(compile_fsm(fixture(), primitive_ids=PRIMITIVES, installed_variants=VARIANTS))
        # Swap first two 8-byte records, then repair digest to isolate order validation.
        body = bytearray(blob[12:])
        body[:8], body[8:16] = body[8:16], body[:8]
        blob[12:] = body
        blob[8:12] = hashlib.blake2s(body, digest_size=4).digest()
        with self.assertRaisesRegex(FsmError, "strictly increasing"):
            parse_fsm(blob, primitive_ids=PRIMITIVES, installed_variants=VARIANTS)
        with self.assertRaisesRegex(FsmError, "unknown firmware primitive"):
            compile_fsm([Transition(0, 1, 1, 0, 99, 0)], primitive_ids=PRIMITIVES, installed_variants=VARIANTS)
        with self.assertRaisesRegex(FsmError, "not locally installed"):
            compile_fsm([Transition(0, 1, 1, 9, 0, 0)], primitive_ids=PRIMITIVES, installed_variants=VARIANTS)

    def test_bad_header_count_digest_and_length(self):
        blob = bytearray(compile_fsm(fixture(), primitive_ids=PRIMITIVES, installed_variants=VARIANTS))
        bad = bytearray(blob); bad[5] = 1
        with self.assertRaises(FsmError): parse_fsm(bad, primitive_ids=PRIMITIVES, installed_variants=VARIANTS)
        bad = bytearray(blob); bad[8] ^= 1
        with self.assertRaisesRegex(FsmError, "digest mismatch"):
            parse_fsm(bad, primitive_ids=PRIMITIVES, installed_variants=VARIANTS)
        with self.assertRaises(FsmError):
            parse_fsm(bytes(blob[:-1]), primitive_ids=PRIMITIVES, installed_variants=VARIANTS)
        for count in (0, 1025):
            bad = bytearray(blob); bad[6:8] = count.to_bytes(2, "big")
            with self.assertRaises(FsmError): parse_fsm(bad, primitive_ids=PRIMITIVES, installed_variants=VARIANTS)

    def make_runtime(self, handler=None, *, bucket=None, lock=None):
        transitions = parse_fsm(compile_fsm(fixture(), primitive_ids=PRIMITIVES, installed_variants=VARIANTS),
                                primitive_ids=PRIMITIVES, installed_variants=VARIANTS)
        calls = []
        handlers = {1: handler or (lambda arg: calls.append(arg) or True)}
        rules = [Rule(), rule()] + [Rule() for _ in range(30)]
        rt = BoundedFsmRuntime(transitions, rules=rules, ctx_sel=1,
                               peer_cap_mask=1 << 0x22, authenticated=True, sender_id=10, lock=lock,
                               token_bucket=bucket or TokenBucket(5), primitive_handlers=handlers,
                               installed_variants=VARIANTS)
        rt.calls = calls
        return rt

    def test_network_admission_then_action_then_state_commit(self):
        rt = self.make_runtime()
        result = rt.step_network_event(0x22, now_ms=0)
        self.assertEqual(result.status, APPLIED)
        self.assertEqual(rt.state, 1)
        self.assertEqual(rt.calls, [7])

    def test_network_denials_do_not_call_action_or_change_state(self):
        rt = self.make_runtime()
        rt.peer_cap_mask = 0
        self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, DROP_OPCODE)
        self.assertEqual((rt.state, rt.calls), (0, []))
        rt = self.make_runtime(bucket=TokenBucket(0))
        self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, DROP_RATE_LIMITED)
        self.assertEqual((rt.state, rt.calls), (0, []))
        rt = self.make_runtime()
        rt.authenticated = False
        self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, DROP_OPCODE)
        self.assertEqual((rt.state, rt.calls), (0, []))

    def test_active_board_lock_denies_before_lookup_or_action(self):
        rt = self.make_runtime(lock=BoardLock(99, 9, 60000))
        self.assertEqual(rt.step_network_event(0x22, now_ms=1).status, DROP_PREREQ_MISMATCH)
        self.assertEqual((rt.state, rt.calls), (0, []))

    def test_action_failure_keeps_state(self):
        rt = self.make_runtime(handler=lambda arg: False)
        self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, DROP_ACTION_FAILED)
        self.assertEqual(rt.state, 0)

    def test_internal_timer_is_separate_and_allowlisted(self):
        rt = self.make_runtime()
        self.assertEqual(rt.step_internal_event(0x80, now_ms=0, trusted_local=False,
                                                internal_event_ids={0x80}).status, DROP_PREREQ_MISMATCH)
        self.assertEqual(rt.step_network_event(0x80, now_ms=0).status, DROP_PREREQ_MISMATCH)
        self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, APPLIED)
        self.assertEqual(rt.step_internal_event(0x80, now_ms=1, trusted_local=True,
                                                internal_event_ids={0x80}).status, APPLIED)
        self.assertEqual(rt.state, 2)

    def test_missing_transition_is_explicit_noop(self):
        rt = self.make_runtime()
        self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, APPLIED)
        result = rt.step_internal_event(0x82, now_ms=1, trusted_local=True, internal_event_ids={0x82})
        self.assertEqual(result.status, NO_TRANSITION)
        self.assertEqual(rt.state, 1)

if __name__ == "__main__":
    unittest.main()
