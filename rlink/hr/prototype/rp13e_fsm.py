"""RP-13E RPFS v1 reference compiler, parser, and bounded FSM runtime.

Research reference only. State is committed only after a locally registered
primitive handler returns successfully. Handlers must make their own external
side effects transactional/idempotent; Python cannot roll back hardware I/O.
"""
from __future__ import annotations
from bisect import bisect_left
from dataclasses import dataclass
import hashlib
import hmac
import struct
from typing import Callable, Mapping, Iterable

MAGIC = b"RPFS"
SCHEMA_VER = 1
HEADER_SIZE = 12
RECORD_SIZE = 8
MIN_TRANSITIONS = 1
MAX_TRANSITIONS = 1024
DROP_BAD_TABLE = "DROP_BAD_TABLE"
DROP_PREREQ_MISMATCH = "DROP_PREREQ_MISMATCH"
DROP_RATE_LIMITED = "DROP_RATE_LIMITED"
DROP_OPCODE = "DROP_OPCODE"
DROP_ACTION_FAILED = "DROP_ACTION_FAILED"
NO_TRANSITION = "NO_TRANSITION"
APPLIED = "APPLIED"

class FsmError(ValueError):
    pass

@dataclass(frozen=True, order=True)
class Transition:
    current_state: int
    event_id: int
    next_state: int
    variant_id: int
    action_id: int = 0
    action_arg: int = 0

    def key(self):
        return (self.current_state, self.event_id)

def _u(value, bits, name):
    if not isinstance(value, int) or not 0 <= value < (1 << bits):
        raise FsmError(f"{name} out of u{bits} range")

def _validate_transition(t: Transition, primitive_ids, installed_variants):
    for name, value in (("current_state", t.current_state), ("event_id", t.event_id),
                        ("next_state", t.next_state), ("variant_id", t.variant_id)):
        _u(value, 8, name)
    _u(t.action_id, 16, "action_id")
    _u(t.action_arg, 16, "action_arg")
    if t.action_id != 0 and t.action_id not in primitive_ids:
        raise FsmError("unknown firmware primitive action_id")
    if t.variant_id not in installed_variants:
        raise FsmError("variant_id is not locally installed")

def compile_fsm(transitions: Iterable[Transition], *,
                primitive_ids: Iterable[int], installed_variants: Iterable[int]) -> bytes:
    rows = list(transitions)
    if not MIN_TRANSITIONS <= len(rows) <= MAX_TRANSITIONS:
        raise FsmError("transition_count must be 1..1024")
    pids, variants = frozenset(primitive_ids), frozenset(installed_variants)
    for pid in pids:
        _u(pid, 16, "registered primitive id")
        if pid == 0:
            raise FsmError("action_id 0 is reserved for no-op")
    for v in variants:
        _u(v, 8, "installed variant id")
    rows.sort(key=lambda t: t.key())
    body = bytearray()
    previous = None
    for t in rows:
        _validate_transition(t, pids, variants)
        if previous is not None and t.key() <= previous:
            raise FsmError("duplicate transition key")
        previous = t.key()
        body.extend(struct.pack(">BBBBHH", t.current_state, t.event_id,
                                t.next_state, t.variant_id, t.action_id, t.action_arg))
    digest = hashlib.blake2s(body, digest_size=4).digest()
    return MAGIC + bytes((SCHEMA_VER, 0)) + len(rows).to_bytes(2, "big") + digest + body

def parse_fsm(blob: bytes, *, primitive_ids: Iterable[int],
              installed_variants: Iterable[int]) -> tuple[Transition, ...]:
    if not isinstance(blob, (bytes, bytearray)) or len(blob) < HEADER_SIZE:
        raise FsmError(DROP_BAD_TABLE + ": truncated header")
    if bytes(blob[:4]) != MAGIC or blob[4] != SCHEMA_VER or blob[5] != 0:
        raise FsmError(DROP_BAD_TABLE + ": magic/version/reserved invalid")
    count = int.from_bytes(blob[6:8], "big")
    if not MIN_TRANSITIONS <= count <= MAX_TRANSITIONS:
        raise FsmError(DROP_BAD_TABLE + ": transition_count out of range")
    if len(blob) != HEADER_SIZE + count * RECORD_SIZE:
        raise FsmError(DROP_BAD_TABLE + ": exact file length required")
    body = bytes(blob[HEADER_SIZE:])
    digest = hashlib.blake2s(body, digest_size=4).digest()
    if not hmac.compare_digest(digest, bytes(blob[8:12])):
        raise FsmError(DROP_BAD_TABLE + ": body digest mismatch")
    pids, variants = frozenset(primitive_ids), frozenset(installed_variants)
    out, previous = [], None
    for i in range(count):
        off = i * RECORD_SIZE
        t = Transition(*struct.unpack(">BBBBHH", body[off:off + RECORD_SIZE]))
        _validate_transition(t, pids, variants)
        if previous is not None and t.key() <= previous:
            raise FsmError(DROP_BAD_TABLE + ": transition keys not strictly increasing")
        previous = t.key()
        out.append(t)
    return tuple(out)

@dataclass(frozen=True)
class StepResult:
    status: str
    state: int
    transition: Transition | None = None

class BoundedFsmRuntime:
    """Binary-search evaluator; external and trusted-local admission are distinct."""
    def __init__(self, transitions, *, rules, ctx_sel: int, peer_cap_mask: int,
                 authenticated: bool, sender_id: int, peer_can_override: bool = False,
                 lock=None, token_bucket=None, primitive_handlers: Mapping[int, Callable] | None = None,
                 installed_variants: Iterable[int] = ()):
        self.transitions = tuple(transitions)
        self.keys = tuple(t.key() for t in self.transitions)
        if any(self.keys[i] >= self.keys[i+1] for i in range(len(self.keys)-1)):
            raise FsmError("runtime transitions must be strictly sorted")
        self.rules = rules
        if not 0 <= ctx_sel < len(rules):
            raise FsmError("ctx_sel out of range")
        self.ctx_sel, self.peer_cap_mask = ctx_sel, peer_cap_mask
        self.authenticated, self.sender_id = authenticated, sender_id
        self.peer_can_override, self.lock = peer_can_override, lock
        self.token_bucket = token_bucket
        self.primitive_handlers = dict(primitive_handlers or {})
        self.installed_variants = frozenset(installed_variants)
        self.state = 0

    def _find(self, state, event_id):
        i = bisect_left(self.keys, (state, event_id))
        return self.transitions[i] if i < len(self.keys) and self.keys[i] == (state, event_id) else None

    def _apply(self, event_id, *, network, now_ms, internal_event_ids=frozenset()):
        if not 0 <= event_id <= 255:
            return StepResult(DROP_PREREQ_MISMATCH, self.state)
        rule = self.rules[self.ctx_sel]
        if network:
            if event_id > 0x7F:
                return StepResult(DROP_PREREQ_MISMATCH, self.state)
            # The event_id is the network opcode. All RPRL checks precede lookup.
            from rp13e_rules import authorize_opcode, authorize_locked_update
            if not authorize_opcode(rule, self.peer_cap_mask, event_id, self.authenticated):
                return StepResult(DROP_OPCODE, self.state)
            if not authorize_locked_update(self.lock, rule, self.peer_can_override,
                                           self.sender_id, self.authenticated, now_ms):
                return StepResult(DROP_PREREQ_MISMATCH, self.state)
            if self.token_bucket is None or not self.token_bucket.admit(now_ms):
                return StepResult(DROP_RATE_LIMITED, self.state)
        else:
            # Internal events are admitted only from this local API and explicit allowlist.
            if event_id < 0x80 or event_id not in internal_event_ids:
                return StepResult(DROP_PREREQ_MISMATCH, self.state)
        candidate = self._find(self.state, event_id)
        if candidate is None:
            return StepResult(NO_TRANSITION, self.state)
        if candidate.variant_id not in self.installed_variants:
            return StepResult(DROP_PREREQ_MISMATCH, self.state)
        if candidate.action_id:
            handler = self.primitive_handlers.get(candidate.action_id)
            if handler is None:
                return StepResult(DROP_PREREQ_MISMATCH, self.state)
            try:
                ok = handler(candidate.action_arg)
            except Exception:
                return StepResult(DROP_ACTION_FAILED, self.state)
            if ok is False:
                return StepResult(DROP_ACTION_FAILED, self.state)
        # The state write is last: no state transition on admission/lookup/action failure.
        self.state = candidate.next_state
        return StepResult(APPLIED, self.state, candidate)

    def step_network_event(self, opcode: int, *, now_ms: int) -> StepResult:
        return self._apply(opcode, network=True, now_ms=now_ms)

    def step_internal_event(self, event_id: int, *, now_ms: int,
                            trusted_local: bool, internal_event_ids: Iterable[int]) -> StepResult:
        if not trusted_local:
            return StepResult(DROP_PREREQ_MISMATCH, self.state)
        return self._apply(event_id, network=False, now_ms=now_ms,
                           internal_event_ids=frozenset(internal_event_ids))
