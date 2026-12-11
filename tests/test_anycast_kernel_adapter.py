import unittest
from integrations.anycast_kernel_adapter import (
    ActionSchema, ParsedAction, Profile, Route, parse_action_args, route_anycast
)

class AnycastKernelAdapterTests(unittest.TestCase):
    def setUp(self):
        self.schemas = {
            (4, 2): ActionSchema(4, 2, Profile.ANYCAST_ACTION_V1),
            (4, 3): ActionSchema(4, 3, Profile.OPAQUE_ARG_V1),
        }

    def test_schema_selects_anycast_profile_and_splits_six_byte_subarg(self):
        raw = bytes.fromhex("ff02010203040506")
        action = parse_action_args(0x0102, 4, 2, raw, self.schemas)
        self.assertEqual(action.anycast_dst_id, 0xFF02)
        self.assertEqual(action.sub_arg, bytes.fromhex("010203040506"))

    def test_opaque_profile_preserves_all_eight_bytes_even_if_prefix_looks_anycast(self):
        raw = bytes.fromhex("ff02010203040506")
        action = parse_action_args(0x0102, 4, 3, raw, self.schemas)
        self.assertEqual(action.opaque_arg, raw)
        self.assertIsNone(action.anycast_dst_id)

    def test_invalid_sender_and_destination_rejected(self):
        with self.assertRaisesRegex(ValueError, "DROP_BAD_ID"):
            parse_action_args(0xFF02, 4, 2, b"12345678", self.schemas)
        with self.assertRaisesRegex(ValueError, "DROP_BAD_ID"):
            parse_action_args(0x0102, 4, 2, b"\x01\x02abcdef", self.schemas)

    def test_unknown_schema_never_guesses_profile(self):
        with self.assertRaisesRegex(ValueError, "no local action schema"):
            parse_action_args(0x0102, 4, 9, b"12345678", self.schemas)

    def test_routing_prefers_local_handler_then_eligible_relay(self):
        action = parse_action_args(0x0102, 4, 2, bytes.fromhex("ff02010203040506"), self.schemas)
        self.assertEqual(route_anycast(action, {0xFF02}, True), Route.LOCAL_HANDLER)
        self.assertEqual(route_anycast(action, set(), True), Route.FORWARD_UNCHANGED)
        self.assertEqual(route_anycast(action, set(), False), Route.DROP_PREREQ_MISMATCH)

    def test_non_anycast_cannot_enter_anycast_router(self):
        action = parse_action_args(0x0102, 4, 3, b"12345678", self.schemas)
        with self.assertRaises(ValueError):
            route_anycast(action, set(), True)

if __name__ == "__main__": unittest.main()
