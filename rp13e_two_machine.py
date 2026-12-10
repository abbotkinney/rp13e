"""Experimental two-machine RP13E conformance primitives.

This is a deterministic test harness, not production enrollment or key management.
Each node owns a distinct identity and local dictionary. Peer keys are provisioned
out-of-band for tests. A manifest check precedes frame decoding; challenge proofs
demonstrate possession of the configured peer key.
"""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import hmac
import json
from typing import Mapping

from rp13e_telemetry import MetricDefinition, decode_inner, encode_inner, QUALITY_VALID
from rp13e_x256 import PeerSecurity, decode_x256, make_tag, X256Error

PROFILE = "rp13e-x256/0.1-experimental"
MANIFEST_SCHEMA = "rp13e-machine-manifest/0.1-experimental"
CHALLENGE_SCHEMA = b"rp13e-machine-challenge/0.1\0"

class ConformanceError(ValueError):
    pass

def canonical_dictionary(definitions: tuple[MetricDefinition, ...]) -> list[dict]:
    rows = [{"metric_id": d.metric_id, "name": d.name, "unit": d.unit, "scale": d.scale}
            for d in definitions]
    rows.sort(key=lambda row: (row["metric_id"], row["name"], row["unit"], row["scale"]))
    if len({row["metric_id"] for row in rows}) != len(rows):
        raise ConformanceError("duplicate metric dictionary ID")
    return rows

def dictionary_digest(definitions: tuple[MetricDefinition, ...]) -> str:
    encoded = json.dumps(canonical_dictionary(definitions), sort_keys=True,
                         separators=(",", ":")).encode()
    return sha256(encoded).hexdigest()

def dictionary_crc32(definitions: tuple[MetricDefinition, ...]) -> int:
    # Wire profile currently binds a 32-bit dictionary fingerprint.
    import zlib
    encoded = json.dumps(canonical_dictionary(definitions), sort_keys=True,
                         separators=(",", ":")).encode()
    return zlib.crc32(encoded) & 0xFFFFFFFF

@dataclass(frozen=True)
class MachineProfile:
    node_id: int
    name: str
    table_hash: int
    key_epoch: int
    context_selector: int
    definitions: tuple[MetricDefinition, ...]

    def __post_init__(self):
        if not 1 <= self.node_id <= 0xFEFF:
            raise ConformanceError("node_id must be unicast 0x0001..0xFEFF")
        if not 0 <= self.table_hash <= 0xFFFFFFFF:
            raise ConformanceError("table_hash must fit u32")
        if not 0 <= self.key_epoch <= 0xFFFFFFFF:
            raise ConformanceError("key_epoch must fit u32")
        if not 0 <= self.context_selector <= 31:
            raise ConformanceError("context_selector must be 0..31")
        canonical_dictionary(self.definitions)

    def manifest(self) -> dict:
        return {"schema": MANIFEST_SCHEMA, "node_id": self.node_id,
            "name": self.name, "profile": PROFILE, "table_hash": self.table_hash,
            "key_epoch": self.key_epoch, "context_selector": self.context_selector,
            "dictionary_sha256": dictionary_digest(self.definitions),
            "dictionary_crc32": dictionary_crc32(self.definitions),
            "dictionary": canonical_dictionary(self.definitions)}

@dataclass
class TrustedPeer:
    profile: MachineProfile
    key: bytes
    replay_state: PeerSecurity

    @classmethod
    def provisioned(cls, profile: MachineProfile, key: bytes) -> "TrustedPeer":
        if len(key) != 32:
            raise ConformanceError("test peer key must be exactly 32 bytes")
        security = PeerSecurity(profile.node_id, key, profile.key_epoch,
            profile.table_hash, dictionary_crc32(profile.definitions),
            frozenset({profile.context_selector}))
        return cls(profile, key, security)

def compare_manifests(expected: MachineProfile, presented: Mapping) -> dict:
    """Compare a remote profile to a locally provisioned expectation."""
    wanted = expected.manifest()
    fields = ("node_id", "profile", "table_hash", "key_epoch",
              "context_selector", "dictionary_sha256", "dictionary_crc32")
    mismatches = [field for field in fields if presented.get(field) != wanted[field]]
    return {"compatible": not mismatches, "mismatches": mismatches,
            "expected_node_id": expected.node_id,
            "presented_node_id": presented.get("node_id")}

def challenge_proof(profile: MachineProfile, key: bytes, challenge: bytes) -> str:
    if len(key) != 32 or not challenge:
        raise ConformanceError("32-byte key and non-empty challenge required")
    manifest = json.dumps(profile.manifest(), sort_keys=True,
                          separators=(",", ":")).encode()
    return hmac.digest(key, CHALLENGE_SCHEMA + challenge + manifest, "sha256").hex()

def verify_challenge(profile: MachineProfile, key: bytes,
                     challenge: bytes, proof_hex: str) -> bool:
    try:
        supplied = bytes.fromhex(proof_hex)
    except ValueError:
        return False
    expected = bytes.fromhex(challenge_proof(profile, key, challenge))
    return hmac.compare_digest(expected, supplied)

def encode_metric(profile: MachineProfile, key: bytes, *, metric_id: int,
                  value, timestamp_offset_s: int, counter: int) -> bytes:
    definitions = {d.metric_id: d for d in profile.definitions}
    definition = definitions.get(metric_id)
    if definition is None:
        raise ConformanceError("sender does not have requested metric ID")
    inner = encode_inner(sender_id=profile.node_id, definition=definition,
        timestamp_offset_s=timestamp_offset_s, value=value,
        quality=QUALITY_VALID, sequence=counter & 0xFF)
    outer_hdr = (0b01 << 6) | (profile.context_selector << 1) | 1
    sender_security = PeerSecurity(profile.node_id, key, profile.key_epoch,
        profile.table_hash, dictionary_crc32(profile.definitions),
        frozenset({profile.context_selector}))
    tag = make_tag(sender_security, outer_hdr, counter, inner)
    return bytes((outer_hdr,)) + counter.to_bytes(2, "big") + inner + tag

def receive_metric(receiver: MachineProfile, trusted_sender: TrustedPeer,
                   presented_manifest: Mapping, wire: bytes,
                   *, session_epoch_s: int) -> dict:
    compatibility = compare_manifests(trusted_sender.profile, presented_manifest)
    if not compatibility["compatible"]:
        raise ConformanceError("peer manifest mismatch: " + ",".join(compatibility["mismatches"]))
    if trusted_sender.profile.node_id == receiver.node_id:
        raise ConformanceError("sender and receiver identities must be distinct")
    if dictionary_digest(trusted_sender.profile.definitions) != dictionary_digest(receiver.definitions):
        raise ConformanceError("receiver local dictionary mismatch")
    if trusted_sender.profile.table_hash != receiver.table_hash:
        raise ConformanceError("receiver table hash mismatch")
    if trusted_sender.profile.context_selector != receiver.context_selector:
        raise ConformanceError("receiver context selector mismatch")
    accepted = decode_x256(wire, {trusted_sender.profile.node_id: trusted_sender.replay_state})
    dictionary = {d.metric_id: d for d in receiver.definitions}
    return decode_inner(accepted.inner_frame, dictionary, session_epoch_s=session_epoch_s)

def build_demo_exchange(sender: MachineProfile, receiver: MachineProfile,
                        sender_to_receiver_key: bytes, *, counter: int = 1) -> dict:
    if dictionary_digest(sender.definitions) != dictionary_digest(receiver.definitions):
        raise ConformanceError("sender and receiver dictionaries differ")
    challenge = b"rp13e-two-machine-ci-challenge-v1"
    return {"sender_manifest": sender.manifest(),
        "receiver_manifest": receiver.manifest(),
        "challenge_hex": challenge.hex(),
        "challenge_proof": challenge_proof(sender, sender_to_receiver_key, challenge),
        "wire_hex": encode_metric(sender, sender_to_receiver_key, metric_id=1,
            value="12.34", timestamp_offset_s=7, counter=counter).hex(),
        "session_epoch_s": 1800000000,
        "expected": {"sender_id": sender.node_id, "metric_id": 1,
            "metric": sender.definitions[0].name, "unit": sender.definitions[0].unit,
            "value": "12.34", "timestamp": 1800000007, "quality": QUALITY_VALID,
            "sequence": counter & 0xFF}}
