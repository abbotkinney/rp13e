"""RP-13E RPRL v1 compiler, strict parser, and bounded policy evaluator.

Reference implementation only; no ESP32/flash integration is implied.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import hmac
import struct

MAGIC = b"RPRL"
SCHEMA_VER = 1
ENTRY_COUNT = 32
HEADER_SIZE = 12
RECORD_SIZE = 16
BODY_SIZE = ENTRY_COUNT * RECORD_SIZE
KNOWN_FLAGS = 0x0F
DROP_PREREQ_MISMATCH = "DROP_PREREQ_MISMATCH"
DROP_RATE_LIMITED = "DROP_RATE_LIMITED"
DROP_OPCODE = "DROP_OPCODE"
DROP_BAD_TABLE = "DROP_BAD_TABLE"


class RulesError(ValueError):
    pass


@dataclass(frozen=True)
class Rule:
    policy_id: int = 0
    policy_flags: int = 0
    lock_priority: int = 0
    max_tokens_per_min: int = 0
    dir_lease_ttl_s: int = 0
    lock_ttl_s: int = 0
    allowed_opcode_mask: int = 0

    @property
    def require_auth(self): return bool(self.policy_flags & 0x01)
    @property
    def allow_relay(self): return bool(self.policy_flags & 0x02)
    @property
    def can_establish_lock(self): return bool(self.policy_flags & 0x04)
    @property
    def can_override_lock(self): return bool(self.policy_flags & 0x08)


def _validate_rule(r: Rule, provisioned: bool = True) -> None:
    vals = (r.policy_id, r.policy_flags, r.lock_priority, r.max_tokens_per_min)
    if any(not isinstance(x, int) or x < 0 or x > 255 for x in vals):
        raise RulesError("u8 field out of range")
    if r.policy_flags & ~KNOWN_FLAGS:
        raise RulesError("reserved policy_flags bits must be zero")
    if not 0 <= r.dir_lease_ttl_s <= 0xFFFF or not 0 <= r.lock_ttl_s <= 0xFFFF:
        raise RulesError("TTL out of u16 range")
    if not 0 <= r.allowed_opcode_mask <= 0xFFFFFFFFFFFFFFFF:
        raise RulesError("allowed_opcode_mask out of u64 range")
    if provisioned and r.policy_id == 0:
        # Unprovisioned entries are valid records, but are never admissible.
        return
    if r.dir_lease_ttl_s == 0:
        raise RulesError("provisioned policy requires nonzero dir_lease_ttl_s")
    if r.can_establish_lock and r.lock_ttl_s == 0:
        raise RulesError("lock-capable policy requires nonzero lock_ttl_s")


def _encode_record(r: Rule) -> bytes:
    _validate_rule(r)
    return struct.pack(">BBBBHHQ", r.policy_id, r.policy_flags,
                       r.lock_priority, r.max_tokens_per_min,
                       r.dir_lease_ttl_s, r.lock_ttl_s,
                       r.allowed_opcode_mask)


def compile_rules(rules: list[Rule]) -> bytes:
    if len(rules) != ENTRY_COUNT:
        raise RulesError("exactly 32 ctx_sel records required")
    body = b"".join(_encode_record(r) for r in rules)
    digest = hashlib.blake2s(body, digest_size=4).digest()
    return MAGIC + bytes((SCHEMA_VER, ENTRY_COUNT)) + b"\\x00\\x00" + digest + body


def parse_rules(blob: bytes) -> tuple[Rule, ...]:
    if not isinstance(blob, (bytes, bytearray)) or len(blob) != HEADER_SIZE + BODY_SIZE:
        raise RulesError(DROP_BAD_TABLE + ": exact file length required")
    if blob[:4] != MAGIC or blob[4] != SCHEMA_VER or blob[5] != ENTRY_COUNT:
        raise RulesError(DROP_BAD_TABLE + ": bad magic/version/count")
    if blob[6:8] != b"\\x00\\x00":
        raise RulesError(DROP_BAD_TABLE + ": reserved header bytes nonzero")
    body = bytes(blob[HEADER_SIZE:])
    expected = hashlib.blake2s(body, digest_size=4).digest()
    if not hmac.compare_digest(expected, bytes(blob[8:12])):
        raise RulesError(DROP_BAD_TABLE + ": body digest mismatch")
    out = []
    for i in range(ENTRY_COUNT):
        off = i * RECORD_SIZE
        vals = struct.unpack(">BBBBHHQ", body[off:off + RECORD_SIZE])
        r = Rule(*vals)
        _validate_rule(r)
        out.append(r)
    return tuple(out)


def authorize_opcode(rule: Rule, peer_cap_mask: int, opcode: int, authenticated: bool) -> bool:
    if rule.policy_id == 0 or (rule.require_auth and not authenticated):
        return False
    return effective_opcode_allowed(rule, peer_cap_mask, opcode)


def effective_opcode_allowed(rule: Rule, peer_cap_mask: int, opcode: int) -> bool:
    if not 0 <= opcode <= 0x3F:
        return False
    return bool((rule.allowed_opcode_mask & peer_cap_mask) & (1 << opcode))


@dataclass
class BoardLock:
    locked_by: int
    priority: int
    expires_at_ms: int


def request_lock(rule: Rule, peer_can_lock: bool, sender_id: int,
                 now_ms: int) -> BoardLock:
    if (not rule.can_establish_lock or not peer_can_lock or
            rule.lock_ttl_s == 0 or not 1 <= sender_id <= 0xFFFE):
        raise RulesError(DROP_PREREQ_MISMATCH)
    return BoardLock(sender_id, rule.lock_priority,
                     now_ms + rule.lock_ttl_s * 1000)


def authorize_locked_update(lock: BoardLock | None, rule: Rule,
                            peer_can_override: bool, sender_id: int,
                            authenticated: bool, now_ms: int) -> bool:
    """Returns True when update may proceed; expiry is evaluated first."""
    if lock is None or now_ms >= lock.expires_at_ms:
        return True
    if not authenticated:
        return False
    if sender_id == lock.locked_by:
        return True
    return bool(rule.can_override_lock and peer_can_override and
                rule.lock_priority >= lock.priority)


class TokenBucket:
    """Integer token bucket; one token per admitted mutation."""
    def __init__(self, capacity_per_minute: int, now_ms: int = 0):
        if not 0 <= capacity_per_minute <= 255:
            raise ValueError("capacity out of range")
        self.capacity = capacity_per_minute
        self.tokens = capacity_per_minute
        self.last_ms = now_ms
        self.remainder = 0

    def admit(self, now_ms: int) -> bool:
        if now_ms < self.last_ms:
            return False
        elapsed = now_ms - self.last_ms
        # Refill at capacity/60000 tokens per ms, retaining fractional credit.
        if self.capacity:
            total = self.remainder + elapsed * self.capacity
            gained, self.remainder = divmod(total, 60000)
            self.tokens = min(self.capacity, self.tokens + gained)
            if self.tokens == self.capacity:
                self.remainder = 0
        self.last_ms = now_ms
        if self.tokens == 0:
            return False
        self.tokens -= 1
        return True
