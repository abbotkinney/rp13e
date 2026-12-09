"""Experimental RP-13E telemetry application profile (opcode 0x24).
Not a ratified RP-13/RP-13E wire contract.
"""
from __future__ import annotations
from dataclasses import dataclass
import struct
from decimal import Decimal, InvalidOperation
OPCODE = 0x24
INNER_LEN = 13
QUALITY_VALID = 0x01
QUALITY_STALE = 0x02
QUALITY_ANOMALY = 0x04
QUALITY_ESTIMATED = 0x08
QUALITY_MISSING = 0x10
KNOWN_QUALITY_MASK = 0x1F
class TelemetryError(ValueError): pass
@dataclass(frozen=True)
class MetricDefinition:
    metric_id: int
    name: str
    unit: str
    scale: int = 0
    def __post_init__(self):
        if not 1 <= self.metric_id <= 0xFFFF: raise TelemetryError("metric_id must be 1..65535")
        if not 0 <= self.scale <= 9: raise TelemetryError("scale must be 0..9")
        if not self.name or not self.unit: raise TelemetryError("metric name and unit are required")
def _scaled_integer(value, scale: int) -> int:
    try: d = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc: raise TelemetryError("value must be a finite decimal") from exc
    if not d.is_finite(): raise TelemetryError("value must be finite")
    scaled = d * (10 ** scale)
    if scaled != scaled.to_integral_value(): raise TelemetryError("value exceeds the metric dictionary's declared scale")
    n = int(scaled)
    if not -(2**31) <= n <= (2**31 - 1): raise TelemetryError("scaled value outside signed int32 range")
    return n
def encode_inner(*, sender_id: int, definition: MetricDefinition, timestamp_offset_s: int, value,
                 quality: int = QUALITY_VALID, sequence: int = 0) -> bytes:
    if not 1 <= sender_id <= 0xFEFF: raise TelemetryError("sender_id must be unicast 0x0001..0xFEFF")
    if not 0 <= timestamp_offset_s <= 0xFFFF: raise TelemetryError("timestamp offset must be 0..65535 seconds from session epoch")
    if not 0 <= sequence <= 0xFF: raise TelemetryError("sequence must fit u8")
    if quality & ~KNOWN_QUALITY_MASK: raise TelemetryError("unknown quality bits")
    if value is None:
        if not (quality & QUALITY_MISSING): raise TelemetryError("null value requires QUALITY_MISSING")
        scaled = 0
    else:
        if quality & QUALITY_MISSING: raise TelemetryError("missing quality cannot carry a numeric value")
        scaled = _scaled_integer(value, definition.scale)
    frame = struct.pack("!BHHHiBB", OPCODE, sender_id, definition.metric_id, timestamp_offset_s, scaled, quality, sequence)
    assert len(frame) == INNER_LEN
    return frame
def decode_inner(frame: bytes, dictionary: dict[int, MetricDefinition], *, session_epoch_s: int) -> dict:
    if len(frame) != INNER_LEN or frame[0] != OPCODE: raise TelemetryError("not an experimental 0x24 telemetry frame")
    _, sender, metric_id, offset, scaled, quality, sequence = struct.unpack("!BHHHiBB", frame)
    if not 1 <= sender <= 0xFEFF: raise TelemetryError("invalid sender ID")
    if quality & ~KNOWN_QUALITY_MASK: raise TelemetryError("unknown quality bits")
    definition = dictionary.get(metric_id)
    if definition is None or definition.metric_id != metric_id: raise TelemetryError("unknown metric dictionary ID")
    if quality & QUALITY_MISSING:
        if scaled != 0: raise TelemetryError("missing record must encode zero value")
        value = None
    else: value = Decimal(scaled) / (10 ** definition.scale)
    return {"sender_id":sender,"metric_id":metric_id,"metric":definition.name,"unit":definition.unit,
            "timestamp":session_epoch_s+offset,"timestamp_offset_s":offset,
            "value":None if value is None else format(value,f".{definition.scale}f"),
            "quality":quality,"sequence":sequence}
