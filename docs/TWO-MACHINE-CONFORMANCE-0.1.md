# RP13E Two-Machine Conformance v0.1 (Experimental)

## Goal

Prove an independent sender and receiver can authenticate identities, compare protocol/dictionary prerequisites, exchange a compact telemetry frame, and reconstruct the same record without shared process memory.

## Implemented test model

- Machine A and Machine B have distinct unicast node IDs and separately constructed profiles.
- Each direction has a distinct 32-byte test key. CI fixtures are not production key provisioning.
- Each machine publishes a manifest containing profile, node ID, table hash, key epoch, context selector, and canonical metric dictionary fingerprints.
- The receiver compares the presented sender manifest against its locally provisioned expectation before decoding.
- A challenge proof is HMAC-SHA256 over a domain-separated challenge and canonical manifest, demonstrating possession of the configured test key.
- Telemetry uses the existing experimental 19-byte x256 envelope and 13-byte 0x24 inner frame. No wire layout or opcode meaning is changed.
- A separate Python process receives a serialized exchange bundle, verifies the challenge proof, checks the manifest, authenticates and replay-checks the frame, then reconstructs the metric using its own dictionary.

## Negative tests

1. Wrong key: authentication rejected.
2. Dictionary mismatch: manifest rejected before decode.
3. Table-hash mismatch: prerequisite mismatch reported.
4. Context mismatch: prerequisite mismatch reported.
5. Tampered frame: authentication rejected.
6. Duplicate counter: replay rejected.
7. Same sender/receiver identity: rejected.
8. Separate process: exact record reconstruction, with no authority grant or state transition.

## Acceptance boundary

This phase demonstrates two independently configured software nodes and a separate receiver process in CI. It does **not** demonstrate two physical computers, network transport, secure enrollment, production key storage, durable replay counters, key rotation, revocation, signed manifests, or cross-runtime C99/JavaScript/ESP32 conformance.

The test bundle passes a test key out-of-band to the receiver. This is intentionally explicit and must not be mistaken for a production credential-distribution design.

## Run

    python -m unittest discover -s tests -p 'test_two_machine_conformance.py' -v
    python scripts/rp13e_two_machine_receiver.py --bundle /tmp/two-machine-bundle.json --output /tmp/two-machine-report.json

## CI evidence

The dedicated GitHub Actions workflow is triggered by pull requests targeting `experiment/machine-semantic-registry-v0.1`. A passing run is required before this experiment is considered qualified.
