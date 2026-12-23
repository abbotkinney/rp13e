"""Transport-independent L-Web logical envelope validator, draft 0.1."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json, re
from typing import Any, Callable, Mapping

ID = re.compile(r"^lweb:(principal|instance|network|resource):[A-Za-z0-9._:-]{1,128}$")
TAG = re.compile(r"^[0-9a-fA-F]{32,256}$")
MAX_BYTES = 16384
MAX_DEPTH = 12
MAX_U64 = (1 << 64) - 1

class EnvelopeError(ValueError):
    def __init__(self, code: str, detail: str):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail = code, detail

@dataclass
class ReplayGuard:
    """In-memory test guard. Production storage must be durable and atomic."""
    highest: dict[tuple[str, int], int] = field(default_factory=dict)
    def check_and_record(self, principal: str, epoch: int, counter: int) -> None:
        key = (principal, epoch)
        if counter <= self.highest.get(key, 0):
            raise EnvelopeError("replay", "counter is not strictly increasing")
        self.highest[key] = counter

def _time(value: Any, field_name: str) -> datetime:
    if not isinstance(value, str):
        raise EnvelopeError("bad_time", f"{field_name} must be ISO-8601 text")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise EnvelopeError("bad_time", f"{field_name} is invalid ISO-8601")
    if parsed.tzinfo is None:
        raise EnvelopeError("bad_time", f"{field_name} requires a timezone")
    return parsed.astimezone(timezone.utc)

def _depth(value: Any, depth: int = 0) -> None:
    if depth > MAX_DEPTH:
        raise EnvelopeError("too_deep", "payload nesting limit exceeded")
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise EnvelopeError("bad_payload", "object keys must be strings")
            _depth(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _depth(item, depth + 1)
    elif value is not None and not isinstance(value, (str, int, float, bool)):
        raise EnvelopeError("bad_payload", "payload contains a non-JSON value")

def validate_envelope(
    envelope: Mapping[str, Any], *,
    capabilities: Mapping[str, Mapping[str, Any]],
    now: datetime | None = None,
    replay_guard: ReplayGuard | None = None,
    signature_verifier: Callable[[Mapping[str, Any]], bool] | None = None,
    approval_verifier: Callable[[Mapping[str, Any], Mapping[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    """Validate structure, capability, signature hook, approval and replay.

    The signature hook must verify a canonical representation binding all
    security-relevant fields, sender identity and key epoch. No crypto profile
    is selected here. Replay state changes only after all other checks pass.
    """
    if not isinstance(envelope, Mapping):
        raise EnvelopeError("bad_envelope", "expected an object")
    try:
        size = len(json.dumps(envelope, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    except (TypeError, ValueError):
        raise EnvelopeError("bad_envelope", "not JSON serializable")
    if size > MAX_BYTES:
        raise EnvelopeError("too_large", "envelope exceeds 16 KiB")
    required = {"lweb_version","message_id","message_type","source","destination",
                "network_id","timestamp","expires_at","resource","capability","payload","security"}
    missing = required - set(envelope)
    if missing:
        raise EnvelopeError("missing_field", "missing " + ", ".join(sorted(missing)))
    if envelope["lweb_version"] != "0.1":
        raise EnvelopeError("unsupported_version", "expected 0.1")
    if not isinstance(envelope["message_id"], str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", envelope["message_id"]):
        raise EnvelopeError("bad_message_id", "invalid message ID")
    if not isinstance(envelope["message_type"], str) or not re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", envelope["message_type"]):
        raise EnvelopeError("bad_message_type", "invalid message type")
    objects = {}
    for name in ("source","destination","resource","capability","security","payload"):
        value = envelope[name]
        if not isinstance(value, Mapping):
            raise EnvelopeError("bad_field", f"{name} must be an object")
        objects[name] = value
    source, destination = objects["source"], objects["destination"]
    resource, cap_ref, security, payload = (objects[x] for x in ("resource","capability","security","payload"))
    principal, instance = source.get("principal_id"), source.get("instance_id")
    if not isinstance(principal, str) or not ID.fullmatch(principal) or not principal.startswith("lweb:principal:"):
        raise EnvelopeError("bad_sender", "invalid source principal")
    if not isinstance(instance, str) or not ID.fullmatch(instance) or not instance.startswith("lweb:instance:"):
        raise EnvelopeError("bad_sender", "invalid source instance")
    dest = destination.get("principal_id")
    if not isinstance(dest, str) or not ID.fullmatch(dest) or not dest.startswith("lweb:principal:"):
        raise EnvelopeError("bad_destination", "invalid destination principal")
    network = envelope["network_id"]
    if not isinstance(network, str) or not ID.fullmatch(network) or not network.startswith("lweb:network:"):
        raise EnvelopeError("bad_network", "invalid network ID")
    resource_id = resource.get("resource_id")
    if not isinstance(resource_id, str) or not ID.fullmatch(resource_id) or not resource_id.startswith("lweb:resource:"):
        raise EnvelopeError("bad_resource", "invalid resource ID")
    if not isinstance(resource.get("resource_type"), str) or not resource["resource_type"]:
        raise EnvelopeError("bad_resource", "resource_type required")
    issued, expires = _time(envelope["timestamp"], "timestamp"), _time(envelope["expires_at"], "expires_at")
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if expires <= issued:
        raise EnvelopeError("bad_expiry", "expires_at must follow timestamp")
    if issued > current:
        raise EnvelopeError("not_yet_valid", "message timestamp is in the future")
    if expires <= current:
        raise EnvelopeError("expired", "message expired")
    _depth(payload)
    cap_id = cap_ref.get("capability_id")
    if not isinstance(cap_id, str) or not cap_id:
        raise EnvelopeError("bad_capability", "capability_id required")
    cap = capabilities.get(cap_id)
    if not isinstance(cap, Mapping):
        raise EnvelopeError("unknown_capability", "not found in trusted registry")
    if cap.get("status") != "active":
        raise EnvelopeError("capability_inactive", "capability is not active")
    if cap.get("subject") != principal:
        raise EnvelopeError("capability_subject_mismatch", "capability belongs to another principal")
    action, actions = payload.get("action"), cap.get("actions")
    if not isinstance(action, str) or not isinstance(actions, list) or action not in actions:
        raise EnvelopeError("action_denied", "action not granted")
    scopes = cap.get("resource_scope")
    if not isinstance(scopes, list) or (resource_id not in scopes and "*" not in scopes):
        raise EnvelopeError("resource_denied", "resource outside capability scope")
    cap_start = _time(cap.get("not_before", "1970-01-01T00:00:00Z"), "capability.not_before")
    cap_end = _time(cap.get("expires_at"), "capability.expires_at")
    if current < cap_start or current >= cap_end:
        raise EnvelopeError("capability_expired", "capability outside validity window")
    epoch, counter = security.get("key_epoch"), security.get("replay_counter")
    if not isinstance(epoch, int) or isinstance(epoch, bool) or epoch < 1:
        raise EnvelopeError("bad_key_epoch", "key_epoch must be positive integer")
    if not isinstance(counter, int) or isinstance(counter, bool) or not 1 <= counter <= MAX_U64:
        raise EnvelopeError("bad_counter", "replay_counter must be positive uint64")
    if not isinstance(security.get("credential_id"), str) or not security["credential_id"]:
        raise EnvelopeError("bad_credential", "credential_id required")
    tag = security.get("authentication_tag")
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        raise EnvelopeError("bad_auth_tag", "expected 16..128 bytes of hex")
    if signature_verifier is None or not signature_verifier(envelope):
        raise EnvelopeError("authentication_failed", "no approved verifier accepted message")
    if cap.get("human_approval_required") is True:
        approval = envelope.get("approval")
        if not isinstance(approval, Mapping) or approval_verifier is None or not approval_verifier(envelope, approval):
            raise EnvelopeError("approval_required", "independent human approval required")
    if replay_guard is not None:
        replay_guard.check_and_record(principal, epoch, counter)
    return {"accepted": True, "message_id": envelope["message_id"],
            "sender": principal, "action": action, "resource_id": resource_id}
