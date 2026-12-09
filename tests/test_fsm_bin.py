"""Cross-layer RPRL + RPFS admission/commit integration tests."""
import unittest

from rp13e_fsm import (
    APPLIED, DROP_ACTION_FAILED, DROP_OPCODE, DROP_PREREQ_MISMATCH,
    DROP_RATE_LIMITED, NO_TRANSITION, BoundedFsmRuntime, Transition,
    compile_fsm, parse_fsm,
)
from rp13e_rules import BoardLock, Rule, TokenBucket

PRIMITIVES = {1}
VARIANTS = {0, 1, 128}
ROWS = (
    Transition(0, 0x22, 1, 1, 1, 7),
    Transition(1, 0x80, 2, 0, 0, 0),
)
RULES = [Rule(), Rule(1, 0x01, 0, 5, 300, 0, 1 << 0x22)] + [Rule() for _ in range(30)]

def make_runtime(*, handler=None, bucket=None, lock=None, authenticated=True, cap=True):
    binary = compile_fsm(ROWS, primitive_ids=PRIMITIVES, installed_variants=VARIANTS)
    parsed = parse_fsm(binary, primitive_ids=PRIMITIVES, installed_variants=VARIANTS)
    calls = []
    fn = handler if handler is not None else lambda arg: calls.append(arg) or True
    rt = BoundedFsmRuntime(
        parsed, rules=RULES, ctx_sel=1, peer_cap_mask=(1 << 0x22) if cap else 0,
        authenticated=authenticated, sender_id=10, lock=lock,
        token_bucket=bucket if bucket is not None else TokenBucket(5),
        primitive_handlers={1: fn}, installed_variants=VARIANTS,
    )
    return rt, calls

class RprlRpfsIntegrationTests(unittest.TestCase):
    def test_admitted_network_event_dispatches_then_commits(self):
        rt, calls = make_runtime()
        result = rt.step_network_event(0x22, now_ms=0)
        self.assertEqual(result.status, APPLIED)
        self.assertEqual((rt.state, calls), (1, [7]))

    def test_rprl_opcode_and_auth_denial_precede_dispatch(self):
        for kwargs in ({"cap": False}, {"authenticated": False}):
            rt, calls = make_runtime(**kwargs)
            self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, DROP_OPCODE)
            self.assertEqual((rt.state, calls), (0, []))

    def test_lock_denial_precedes_dispatch(self):
        rt, calls = make_runtime(lock=BoardLock(99, 9, 60000))
        self.assertEqual(rt.step_network_event(0x22, now_ms=1).status, DROP_PREREQ_MISMATCH)
        self.assertEqual((rt.state, calls), (0, []))

    def test_rate_limit_denial_precedes_dispatch(self):
        rt, calls = make_runtime(bucket=TokenBucket(0))
        self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, DROP_RATE_LIMITED)
        self.assertEqual((rt.state, calls), (0, []))

    def test_primitive_failure_does_not_commit_state(self):
        rt, calls = make_runtime(handler=lambda arg: False)
        self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, DROP_ACTION_FAILED)
        self.assertEqual((rt.state, calls), (0, []))

    def test_timer_is_local_only_and_requires_allowlist(self):
        rt, calls = make_runtime()
        self.assertEqual(rt.step_network_event(0x80, now_ms=0).status, DROP_PREREQ_MISMATCH)
        self.assertEqual(rt.step_internal_event(0x80, now_ms=0, trusted_local=False,
                                                internal_event_ids={0x80}).status, DROP_PREREQ_MISMATCH)
        self.assertEqual(rt.state, 0)
        self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, APPLIED)
        self.assertEqual(rt.step_internal_event(0x80, now_ms=1, trusted_local=True,
                                                internal_event_ids={0x80}).status, APPLIED)
        self.assertEqual(rt.state, 2)

    def test_missing_transition_is_clean_noop(self):
        rt, calls = make_runtime()
        self.assertEqual(rt.step_network_event(0x22, now_ms=0).status, APPLIED)
        result = rt.step_internal_event(0x81, now_ms=1, trusted_local=True,
                                        internal_event_ids={0x81})
        self.assertEqual(result.status, NO_TRANSITION)
        self.assertEqual(rt.state, 1)

if __name__ == "__main__":
    unittest.main()
