# RP-13E → Venice Kernel action-profile adapter

Implements the parser/routing boundary for the existing `anycast-action-v1` profile.

- The receiver selects the profile strictly from its locally provisioned `(tpl_id, btn_id)` schema.
- `opaque-arg-v1` preserves all eight bytes unchanged, even if they resemble an Anycast identifier.
- `anycast-action-v1` parses bytes 0..1 as the big-endian service destination and bytes 2..7 as the six-byte service argument.
- Sender identity must be a unicast ID. Anycast destinations must be in `0xFF00..0xFFFE`.
- A local registered handler gets first opportunity; otherwise an eligible relay forwards the original frame unchanged; otherwise the intent is rejected.
- Parsing and routing do not execute actions, create peer entries, authenticate the sender, or grant Kernel execution permission.

This adapter intentionally does not implement the not-yet-conformant 19-byte outer envelope or claim cross-runtime RP-13E conformance.

Run:

```sh
python3 -m unittest discover -s tests -v
```
