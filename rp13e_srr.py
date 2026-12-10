"""RP13E Smart Registry Runtime SRR-1 (experimental host reference).

This module adds a versioned 16-bit definition registry, deterministic manifest
hashing, triple lookup indexes, dictionary negotiation, an 8-byte instruction
encoding, a bounded lazy working-set cache, and an authorization-gated local
dispatcher. Registry data never installs executable code: handlers are supplied
by the local runtime and every dispatch requires an authorization callback.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from hashlib import sha256
import json
import struct
from typing import Callable, Iterable, Mapping

SCHEMA = "rp13e-srr/1.0-experimental"
PROTOCOL_MAJOR = 1
MAX_DEFINITION_ID = 0xFFFF
MAX_OPCODE = 0x3F
INSTRUCTION = struct.Struct(">BH BhH".replace(" ", ""))
OPERATORS = {"eq": 0, "ne": 1, "lt": 2, "le": 3, "gt": 4, "ge": 5}
OPERATOR_NAMES = {value: key for key, value in OPERATORS.items()}


@dataclass(frozen=True)
class Definition:
    definition_id: int
    kind: str
    name: str
    payload: Mapping[str, object]

    def __post_init__(self):
        if not 1 <= self.definition_id <= MAX_DEFINITION_ID:
            raise ValueError("definition_id must be 1..65535; zero is reserved")
        if not self.kind or not self.name:
            raise ValueError("definition kind and name are required")
        if not isinstance(self.payload, Mapping):
            raise TypeError("definition payload must be a mapping")

    def canonical(self) -> dict:
        return {"id": self.definition_id, "kind": self.kind,
                "name": self.name, "payload": dict(self.payload)}


class SRRRegistry:
    """Immutable registry snapshot with three purpose-built lookup indexes."""

    def __init__(self, definitions: Iterable[Definition], version: str = "1.0.0"):
        rows = tuple(sorted(definitions, key=lambda item: item.definition_id))
        ids = [item.definition_id for item in rows]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate definition ID")
        self.version = version
        self.definitions = rows
        self.by_id = {item.definition_id: item for item in rows}
        event_state: dict[tuple[int, int], list[int]] = {}
        action_capability: dict[tuple[int, int], list[int]] = {}
        action: dict[int, list[int]] = {}
        for item in rows:
            p = item.payload
            if item.kind == "transition":
                if "state_id" in p and "event_id" in p:
                    key = (int(p["state_id"]), int(p["event_id"]))
                    event_state.setdefault(key, []).append(item.definition_id)
            if item.kind == "handler":
                if "action_id" in p and "capability_id" in p:
                    key = (int(p["action_id"]), int(p["capability_id"]))
                    action_capability.setdefault(key, []).append(item.definition_id)
                if "action_id" in p:
                    action.setdefault(int(p["action_id"]), []).append(item.definition_id)
        self.by_event_state = {key: tuple(value) for key, value in event_state.items()}
        self.by_action_capability = {key: tuple(value) for key, value in action_capability.items()}
        self.by_action = {key: tuple(value) for key, value in action.items()}
        self._canonical = json.dumps(
            {"schema": SCHEMA, "version": version,
             "definitions": [item.canonical() for item in rows]},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")
        self.digest = sha256(self._canonical).hexdigest()

    def get(self, definition_id: int) -> Definition:
        try:
            return self.by_id[definition_id]
        except KeyError as exc:
            raise KeyError(f"unknown SRR definition ID {definition_id}") from exc

    def lookup_event_state(self, state_id: int, event_id: int) -> tuple[int, ...]:
        return self.by_event_state.get((state_id, event_id), ())

    def lookup_action_capability(self, action_id: int, capability_id: int) -> tuple[int, ...]:
        return self.by_action_capability.get((action_id, capability_id), ())

    def hello(self) -> dict:
        return {"schema": SCHEMA, "protocol_major": PROTOCOL_MAJOR,
                "version": self.version, "digest_sha256": self.digest,
                "definition_count": len(self.definitions)}

    def manifest(self) -> bytes:
        return self._canonical


def negotiate(local: SRRRegistry, remote_hello: Mapping[str, object]) -> dict:
    """Negotiate dictionary identity; mismatch never silently aliases IDs."""
    same_major = remote_hello.get("protocol_major") == PROTOCOL_MAJOR
    same_schema = remote_hello.get("schema") == SCHEMA
    same_version = remote_hello.get("version") == local.version
    same_digest = remote_hello.get("digest_sha256") == local.digest
    matched = bool(same_major and same_schema and same_version and same_digest)
    return {"compatible": matched,
            "mode": "shared_dictionary" if matched else "manifest_exchange_required",
            "reason": "exact_match" if matched else "dictionary_or_protocol_mismatch",
            "local_digest": local.digest,
            "remote_digest": remote_hello.get("digest_sha256")}


class WorkingSetCache:
    """Bounded LRU cache that loads definitions on demand from a backing store."""

    def __init__(self, loader: Callable[[int], Definition], capacity: int = 64):
        if capacity < 1:
            raise ValueError("cache capacity must be positive")
        self.loader = loader
        self.capacity = capacity
        self._items: OrderedDict[int, Definition] = OrderedDict()
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def get(self, definition_id: int) -> Definition:
        if definition_id in self._items:
            self.hits += 1
            self._items.move_to_end(definition_id)
            return self._items[definition_id]
        self.misses += 1
        value = self.loader(definition_id)
        if not isinstance(value, Definition) or value.definition_id != definition_id:
            raise ValueError("backing store returned an invalid definition")
        self._items[definition_id] = value
        if len(self._items) > self.capacity:
            self._items.popitem(last=False)
            self.evictions += 1
        return value

    def stats(self) -> dict:
        return {"capacity": self.capacity, "resident": len(self._items),
                "hits": self.hits, "misses": self.misses,
                "evictions": self.evictions}


@dataclass(frozen=True)
class Instruction:
    opcode: int
    sensor_id: int
    operator: int
    threshold: int
    action_id: int

    def encode(self) -> bytes:
        if not 0 <= self.opcode <= MAX_OPCODE:
            raise ValueError("opcode outside preserved RPRL executable range 0x00..0x3F")
        if not 1 <= self.sensor_id <= MAX_DEFINITION_ID:
            raise ValueError("sensor_id must be 1..65535")
        if self.operator not in OPERATOR_NAMES:
            raise ValueError("unsupported comparison operator")
        if not -32768 <= self.threshold <= 32767:
            raise ValueError("threshold must fit signed 16-bit")
        if not 1 <= self.action_id <= MAX_DEFINITION_ID:
            raise ValueError("action_id must be 1..65535")
        return INSTRUCTION.pack(self.opcode, self.sensor_id, self.operator,
                                self.threshold, self.action_id)

    @classmethod
    def decode(cls, data: bytes) -> "Instruction":
        if len(data) != INSTRUCTION.size:
            raise ValueError("SRR instruction must be exactly 8 bytes")
        result = cls(*INSTRUCTION.unpack(data))
        result.encode()  # validate decoded fields
        return result


def _compare(left: float, operator: int, right: int) -> bool:
    if operator == OPERATORS["eq"]: return left == right
    if operator == OPERATORS["ne"]: return left != right
    if operator == OPERATORS["lt"]: return left < right
    if operator == OPERATORS["le"]: return left <= right
    if operator == OPERATORS["gt"]: return left > right
    if operator == OPERATORS["ge"]: return left >= right
    raise ValueError("unsupported comparison operator")


class SRRRuntime:
    """Local dispatcher; registry data cannot provide or install code."""

    def __init__(self, registry: SRRRegistry,
                 handlers: Mapping[int, Callable[[dict], object]],
                 authorize: Callable[[int, Definition], bool],
                 cache: WorkingSetCache | None = None):
        self.registry = registry
        self.handlers = dict(handlers)
        self.authorize = authorize
        self.cache = cache

    def _get(self, definition_id: int) -> Definition:
        return self.cache.get(definition_id) if self.cache else self.registry.get(definition_id)

    def execute(self, encoded: bytes, sensor_values: Mapping[int, float],
                context: Mapping[str, object] | None = None) -> dict:
        instruction = Instruction.decode(encoded)
        sensor = self._get(instruction.sensor_id)
        action = self._get(instruction.action_id)
        if sensor.kind != "sensor" or action.kind != "action":
            raise ValueError("instruction references wrong definition kinds")
        if not self.authorize(instruction.opcode, action):
            return {"status": "denied", "reason": "policy_denied"}
        if instruction.sensor_id not in sensor_values:
            return {"status": "deferred", "reason": "sensor_value_unavailable"}
        value = float(sensor_values[instruction.sensor_id])
        if not _compare(value, instruction.operator, instruction.threshold):
            return {"status": "no_match"}
        handler_id = int(action.payload.get("handler_id", 0))
        handler = self.handlers.get(handler_id)
        if handler is None:
            return {"status": "unavailable", "reason": "local_handler_not_installed"}
        result = handler({"sensor_id": instruction.sensor_id, "value": value,
                          "action_id": instruction.action_id,
                          "context": dict(context or {})})
        return {"status": "executed", "handler_id": handler_id, "result": result}
