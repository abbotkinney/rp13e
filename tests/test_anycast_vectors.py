import json
import unittest
from pathlib import Path
from integrations.anycast_kernel_adapter import (
    ActionSchema, Profile, parse_action_args, route_anycast
)

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / "vectors" / "kernel_anycast_adapter_v1.json").read_text())


class SharedVectorTests(unittest.TestCase):
    def test_python_adapter_conforms_to_shared_vectors(self):
        for vector in VECTORS["cases"]:
            with self.subTest(vector=vector["id"]):
                schemas = {}
                if vector["profile"]:
                    profile = Profile(vector["profile"])
                    schemas[(vector["tpl_id"], vector["btn_id"])] = ActionSchema(
                        vector["tpl_id"], vector["btn_id"], profile)
                raw = bytes.fromhex(vector["args_hex"])
                if "expected_error" in vector:
                    with self.assertRaisesRegex(ValueError, vector["expected_error"]):
                        parse_action_args(vector["sender_id"], vector["tpl_id"],
                                          vector["btn_id"], raw, schemas)
                    continue
                action = parse_action_args(vector["sender_id"], vector["tpl_id"],
                                           vector["btn_id"], raw, schemas)
                expected = vector["expected"]
                if expected["kind"] == "opaque":
                    self.assertEqual(action.opaque_arg.hex(), expected["opaque_arg_hex"])
                else:
                    self.assertEqual(action.anycast_dst_id, expected["destination"])
                    self.assertEqual(action.sub_arg.hex(), expected["sub_arg_hex"])
                    self.assertEqual(
                        route_anycast(action, set(vector["handlers"]), vector["relay_eligible"]).value,
                        expected["route"],
                    )


if __name__ == "__main__":
    unittest.main()
