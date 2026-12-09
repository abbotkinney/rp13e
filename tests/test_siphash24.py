import json
import unittest
from pathlib import Path
from siphash24 import siphash24_le_bytes

class SipHash24Vectors(unittest.TestCase):
    def test_shared_vectors(self):
        vectors = json.loads(Path("golden_vectors_siphash24.json").read_text())["vectors"]
        for vector in vectors:
            with self.subTest(vector=vector["id"]):
                actual = siphash24_le_bytes(bytes.fromhex(vector["key_hex"]), bytes.fromhex(vector["message_hex"]))
                self.assertEqual(actual.hex(), vector["output_le_hex"])
                self.assertEqual(actual[:3].hex(), vector["tag24_hex"])

    def test_key_length(self):
        with self.assertRaises(ValueError):
            siphash24_le_bytes(b"short", b"")

if __name__ == "__main__":
    unittest.main()
