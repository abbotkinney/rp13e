"""R-LINK Universal Adapter Interface v0.3.

The adapter owns exactly one native link/MAC. R-LINK may select routes and
apply policy, but never schedules RF, invents link acknowledgements, or
claims delivery before the native stack reports it.
"""
from __future__ import annotations
import hashlib, json, re, time\nfrom datetime import datetime

CONTRACT_VERSION = "0.3"
TRANSPORTS = {"meshtastic", "meshcore", "reticulum-rnode", "ham-kiss", "wireguard-gateway"}
CAPABILITIES = {"receive", "send", "unicast", "broadcast", "channel_datagrams", "delivery_receipts", "spectrum_observations", "node_inventory"}
IDENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,95}$")

class ContractError(ValueError):
    pass

def validate_manifest(m: dict) -> dict:
    if not isinstance(m, dict): raise ContractError("manifest must be an object")
    required = ("adapter_id", "gateway_id", "name", "version", "transport", "native_stack", "capabilities", "max_payload_bytes")
    missing = [k for k in required if k not in m]
    if missing: raise ContractError("missing fields: " + ", ".join(missing))
    for key in ("adapter_id", "gateway_id", "name", "version", "native_stack"):
        value = m[key]
        if not isinstance(value, str) or not value.strip() or len(value) > 96: raise ContractError(key + " must be a non-empty string <=96 chars")
    if not IDENT.fullmatch(m["adapter_id"]) or not IDENT.fullmatch(m["gateway_id"]): raise ContractError("adapter_id and gateway_id must be stable identifiers")
    if m["transport"] not in TRANSPORTS: raise ContractError("unsupported transport")
    if not isinstance(m["capabilities"], list) or not m["capabilities"] or any(c not in CAPABILITIES for c in m["capabilities"]): raise ContractError("capabilities must be a non-empty list of known capabilities")
    if len(set(m["capabilities"])) != len(m["capabilities"]): raise ContractError("duplicate capability")\n    if m["transport"] == "meshcore" and "unicast" in m["capabilities"]: raise ContractError("MeshCore adapter cannot advertise per-peer unicast")
    size = m["max_payload_bytes"]
    if isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= 65535: raise ContractError("max_payload_bytes out of range")
    if m.get("mac_owned_by_gateway") is not True: raise ContractError("mac_owned_by_gateway must be true")
    if m.get("native_reliability_owned_by_gateway") is not True: raise ContractError("native_reliability_owned_by_gateway must be true")
    if m["transport"] == "ham-kiss":
        if m.get("encrypted_payloads") is not False: raise ContractError("ham-kiss adapters must explicitly reject encrypted payloads")
        if m.get("automatic_cross_transport_forwarding") is not False: raise ContractError("ham-kiss cross-transport forwarding must be disabled")
        if "send" in m["capabilities"] and m.get("operator_tx_gate") is not True: raise ContractError("ham-kiss TX requires an explicit operator_tx_gate")
    out = dict(m)
    out["contract_version"] = CONTRACT_VERSION
    out["manifest_sha256"] = hashlib.sha256(json.dumps({k:v for k,v in out.items() if k != "manifest_sha256"}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return out

def normalized_event(e: dict, manifest: dict) -> dict:
    if not isinstance(e, dict): raise ContractError("event must be an object")
    required = ("event_id", "node_id", "channel_id", "direction", "observed_at", "payload_bytes", "delivery_state")
    if any(k not in e for k in required): raise ContractError("event missing normalized fields")
    if e.get("transport", manifest["transport"]) != manifest["transport"]: raise ContractError("event transport does not match adapter manifest")\n    for key in ("event_id", "node_id", "channel_id"):\n        if not isinstance(e[key], str) or not e[key] or len(e[key]) > 96: raise ContractError(key + " must be a non-empty string <=96 chars")
    if e["direction"] not in {"rx", "tx", "forward", "receipt"}: raise ContractError("invalid direction")
    if e["delivery_state"] not in {"observed", "queued", "custody", "delivered", "failed", "expired", "rejected"}: raise ContractError("invalid delivery_state")
    if isinstance(e["payload_bytes"], bool) or not isinstance(e["payload_bytes"], int) or not 0 <= e["payload_bytes"] <= manifest["max_payload_bytes"]: raise ContractError("payload_bytes exceeds adapter limit")
    if not isinstance(e["observed_at"], str) or len(e["observed_at"]) > 40: raise ContractError("invalid observed_at")\n    try: datetime.fromisoformat(e["observed_at"].replace("Z", "+00:00"))\n    except ValueError: raise ContractError("observed_at must be ISO-8601")
    return {**e, "transport": manifest["transport"], "gateway_id": manifest["gateway_id"], "adapter_id": manifest["adapter_id"]}

def registration_record(manifest: dict, registered_by: str = "operator") -> dict:
    m = validate_manifest(manifest)
    return {"adapter_id":m["adapter_id"], "gateway_id":m["gateway_id"], "transport":m["transport"], "name":m["name"], "version":m["version"], "manifest_sha256":m["manifest_sha256"], "capabilities":m["capabilities"], "registered_by":registered_by, "registered_at":time.time(), "active":True, "mac_owned_by_gateway":True}
