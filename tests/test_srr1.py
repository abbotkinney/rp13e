import unittest

from rp13e_srr import (
    Definition, Instruction, OPERATORS, SRRRegistry, SRRRuntime,
    WorkingSetCache, negotiate,
)


def fixture_registry():
    return SRRRegistry([
        Definition(1, "sensor", "temperature", {"unit": "C"}),
        Definition(2, "action", "notify", {"handler_id": 7}),
        Definition(3, "transition", "hot-event", {"state_id": 4, "event_id": 9}),
        Definition(4, "handler", "notify-handler", {"action_id": 2, "capability_id": 11}),
    ])


class SRR1Tests(unittest.TestCase):
    def test_dictionary_ids_and_three_indexes(self):
        reg = fixture_registry()
        self.assertEqual(reg.get(1).name, "temperature")
        self.assertEqual(reg.lookup_event_state(4, 9), (3,))
        self.assertEqual(reg.lookup_action_capability(2, 11), (4,))

    def test_hash_is_deterministic_and_order_independent(self):
        a = fixture_registry()
        b = SRRRegistry(reversed(a.definitions))
        self.assertEqual(a.digest, b.digest)
        self.assertEqual(a.manifest(), b.manifest())

    def test_duplicate_or_zero_ids_rejected(self):
        with self.assertRaises(ValueError):
            SRRRegistry([Definition(1, "sensor", "a", {}),
                         Definition(1, "sensor", "b", {})])
        with self.assertRaises(ValueError):
            Definition(0, "sensor", "reserved", {})

    def test_hello_requires_exact_dictionary_match(self):
        reg = fixture_registry()
        self.assertTrue(negotiate(reg, reg.hello())["compatible"])
        other = dict(reg.hello(), digest_sha256="0" * 64)
        self.assertFalse(negotiate(reg, other)["compatible"])
        self.assertEqual(negotiate(reg, other)["mode"], "manifest_exchange_required")

    def test_compact_instruction_is_exactly_eight_bytes(self):
        ins = Instruction(0x24, 1, OPERATORS["gt"], 30, 2)
        encoded = ins.encode()
        self.assertEqual(len(encoded), 8)
        self.assertEqual(Instruction.decode(encoded), ins)

    def test_instruction_preserves_opcode_authorization_boundary(self):
        with self.assertRaises(ValueError):
            Instruction(0x40, 1, OPERATORS["gt"], 30, 2).encode()

    def test_lazy_lru_cache_loads_on_demand_and_evicts(self):
        reg = fixture_registry()
        loads = []
        cache = WorkingSetCache(lambda key: (loads.append(key) or reg.get(key)), capacity=2)
        cache.get(1); cache.get(1); cache.get(2); cache.get(3); cache.get(1)
        self.assertEqual(loads, [1, 2, 3, 1])
        self.assertEqual(cache.stats(), {
            "capacity": 2, "resident": 2, "hits": 1, "misses": 4, "evictions": 2})

    def test_runtime_requires_local_policy_authorization(self):
        reg = fixture_registry()
        calls = []
        runtime = SRRRuntime(reg, {7: lambda data: calls.append(data) or "ok"},
                             authorize=lambda opcode, action: False)
        result = runtime.execute(Instruction(0x24, 1, OPERATORS["gt"], 30, 2).encode(),
                                 {1: 35})
        self.assertEqual(result["status"], "denied")
        self.assertEqual(calls, [])

    def test_runtime_executes_only_installed_local_handler(self):
        reg = fixture_registry()
        runtime = SRRRuntime(reg, {7: lambda data: "notified"},
                             authorize=lambda opcode, action: opcode == 0x24)
        result = runtime.execute(Instruction(0x24, 1, OPERATORS["gt"], 30, 2).encode(),
                                 {1: 35}, {"source": "test"})
        self.assertEqual(result, {"status": "executed", "handler_id": 7, "result": "notified"})

    def test_runtime_does_not_execute_on_nonmatching_value(self):
        reg = fixture_registry()
        runtime = SRRRuntime(reg, {7: lambda data: self.fail("must not execute")},
                             authorize=lambda opcode, action: True)
        result = runtime.execute(Instruction(0x24, 1, OPERATORS["gt"], 30, 2).encode(),
                                 {1: 20})
        self.assertEqual(result["status"], "no_match")


if __name__ == "__main__":
    unittest.main(verbosity=2)
