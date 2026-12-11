#!/usr/bin/env python3
"""Generate the C99 test header from the shared RP-13E JSON vectors."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vectors" / "kernel_anycast_adapter_v1.json"
OUTPUT = ROOT / "c" / "generated_anycast_vectors.h"
PROFILE = {None: 0, "opaque-arg-v1": 1, "anycast-action-v1": 2}
ERROR = {None: 0, "DROP_BAD_ID": 1, "DROP_PREREQ_MISMATCH": 3}
ROUTE = {None: 0, "not-applicable": 0, "local-handler": 1,
         "forward-unchanged": 2, "drop-prereq-mismatch": 3}

def arr(hex_text, size):
    data = bytes.fromhex(hex_text)
    if len(data) != size:
        raise ValueError(f"expected {size} bytes, got {len(data)}")
    return ", ".join(f"0x{x:02X}" for x in data)

def generate():
    vectors = json.loads(SOURCE.read_text())
    rows = []
    for v in vectors["cases"]:
        expected = v.get("expected", {})
        kind = 0 if expected.get("kind") == "opaque" else 1 if expected.get("kind") == "anycast" else 0
        handlers = list(v.get("handlers", []))[:4]
        handlers += [0] * (4 - len(handlers))
        rows.append(
            "    { " + json.dumps(v["id"]) + f", {v['sender_id']}, {v['tpl_id']}, {v['btn_id']}, "
            + "{ " + arr(v["args_hex"], 8) + " }, "
            + f"{PROFILE[v.get('profile')]}, {ERROR[v.get('expected_error')]}, {kind}, "
            + f"{expected.get('destination', 0)}, {{ " + arr(expected.get("sub_arg_hex", "000000000000"), 6) + " }, "
            + "{ " + arr(expected.get("opaque_arg_hex", "0000000000000000"), 8) + " }, "
            + "{ " + ", ".join(str(x) for x in handlers) + " }, "
            + f"{len(v.get('handlers', []))}, {1 if v.get('relay_eligible') else 0}, "
            + f"{ROUTE[expected.get('route')]}" + " }"
        )
    return """/* Generated from vectors/kernel_anycast_adapter_v1.json; do not edit. */
#ifndef RP13E_GENERATED_ANYCAST_VECTORS_H
#define RP13E_GENERATED_ANYCAST_VECTORS_H
#include <stdint.h>
typedef struct {
    const char *id;
    uint16_t sender_id;
    uint8_t tpl_id, btn_id;
    uint8_t args[8];
    uint8_t profile, expected_error, expected_kind;
    uint16_t expected_destination;
    uint8_t expected_sub_arg[6];
    uint8_t expected_opaque[8];
    uint16_t handlers[4];
    uint8_t handler_count, relay_eligible, expected_route;
} anycast_vector_t;
static const anycast_vector_t anycast_vectors[] = {
""" + ",\n".join(rows) + """
};
#endif
"""

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generated = generate()
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != generated:
            raise SystemExit("generated C vectors are out of date; run tools/generate_anycast_c_vectors.py")
    else:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(generated)
