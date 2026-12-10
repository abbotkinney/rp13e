# RP13E Smart Registry Runtime SRR-1 (Experimental)

**Status:** host-side Python reference prototype on an isolated research branch. It is not a ratified RP13E wire extension, not ESP32 firmware, and does not grant execution authority.

## Compatibility and separation

- Preserves the existing 13-byte RP13 frame and experimental 19-byte x256 envelope.
- Does not change existing RP13/RP13E opcodes or their meanings.
- Instruction opcodes remain restricted to `0x00..0x3F`, preserving the existing RPRL executable authorization boundary.
- The 16-bit definition ID namespace is separate from the opcode namespace. ID zero is reserved; IDs 1..65535 are available per registry namespace.
- Semantic registry facts remain descriptive. RPRL authorizes; RPFS controls state transitions; SRR resolves local definitions and dispatches only locally installed handlers.

## Components

1. **Versioned dictionary:** definitions have stable 16-bit IDs, kind, name, and canonical payload.
2. **Deterministic identity:** canonical UTF-8 JSON and SHA-256 digest identify an exact registry snapshot.
3. **Three indexes:** ID -> definition; (state ID, event ID) -> transition definitions; (action ID, capability ID) -> handler definitions. These are indexes over one definition set, not duplicated registries.
4. **Hello negotiation:** schema, protocol major, semantic version, digest, and count. Only an exact schema/version/hash match permits shared-dictionary mode. A mismatch requires manifest exchange; IDs are never silently assumed compatible.
5. **Compact instruction:** exactly 8 bytes: opcode u8, sensor ID u16, comparison operator u8, signed threshold i16, action ID u16. All multibyte fields are big-endian.
6. **Working-set cache:** bounded LRU cache loads definitions on demand and reports hit/miss/eviction counts.
7. **Machine runtime:** compares a supplied sensor value and calls only a handler installed locally. A caller-supplied authorization callback must approve every instruction. Registry payloads cannot contain executable code.

## Eight-byte instruction layout

| Offset | Width | Field |
|---:|---:|---|
| 0 | 1 | opcode (0x00..0x3F) |
| 1 | 2 | sensor definition ID |
| 3 | 1 | operator (eq/ne/lt/le/gt/ge = 0..5) |
| 4 | 2 | signed threshold |
| 6 | 2 | action definition ID |

This is a reference instruction format, not an RP13E frame. It is not automatically transported in the 13-byte frame.

## Memory and vocabulary implications

A 16-bit definition ID represents up to 65,535 nonzero IDs in a namespace. It does not mean that 65,535 behaviors are implemented, authorized, or resident in RAM. The registry can be persisted externally and only a bounded working set cached in RAM. The three indexes add metadata overhead, which must be measured on target hardware before selecting index representations for constrained nodes.

The compact instruction is 8 bytes. Compared with a hypothetical 32-byte textual action label plus equivalent fields, it can reduce the action-reference portion substantially; actual end-to-end savings depend on the prior encoding and dictionary distribution.

## Security requirements

- Never execute code received in a registry manifest.
- Reject duplicate IDs, reserved ID zero, malformed instructions, unknown definition IDs, and kind mismatches.
- Require a local policy authorization callback for every execution.
- Require a locally installed handler; missing handlers fail closed.
- Do not infer policy approval from dictionary membership or successful negotiation.
- Production federation still needs authenticated peer identity, signed manifests, key rotation, expiry/revocation, anti-rollback, and atomic persistent updates.

## Tests

Run:

```sh
python -m unittest discover -s tests -p 'test_srr1.py' -v
python -m unittest discover -s tests -p 'test_semantic_registry.py' -v
python -m unittest discover -s tests -p 'test_semantic_policy_adapter.py' -v
```

The first suite checks deterministic manifests, triple lookup indexes, exact dictionary negotiation, 8-byte encoding, opcode-boundary rejection, lazy cache behavior, policy denial, local-handler dispatch, and non-matching conditions.

## Verification still required

This branch is a host reference prototype. CI must pass before the stage is accepted. Cross-language Python/C99/JavaScript conformance, target-RAM benchmarks, ESP32 integration, signed federation, and durable atomic registry updates remain separate gates.
