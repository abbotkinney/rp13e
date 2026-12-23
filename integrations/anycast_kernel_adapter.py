"""Strict RP-13E anycast-action-v1 adapter for local Kernel intent routing.

The local (tpl_id, btn_id) schema selects the profile. Payload bytes are never
used to guess whether an action is opaque or anycast. This module parses and
routes intent; it does not execute service actions or grant authority.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Mapping


ANYCAST_MIN = 0xFF00
ANYCAST_MAX = 0xFFFE
UNICAST_MIN = 0x0001
UNICAST_MAX = 0xFEFF


class Profile(str, Enum):
    OPAQUE_ARG_V1 = "opaque-arg-v1"
    ANYCAST_ACTION_V1 = "anycast-action-v1"


class Route(str, Enum):
    LOCAL_HANDLER = "local-handler"
    FORWARD_UNCHANGED = "forward-unchanged"
    DROP_PREREQ_MISMATCH = "drop-prereq-mismatch"


@dataclass(frozen=True)
class ActionSchema:
    tpl_id: int
    btn_id: int
    profile: Profile


@dataclass(frozen=True)
class ParsedAction:
    sender_id: int
    tpl_id: int
    btn_id: int
    profile: Profile
    opaque_arg: bytes | None = None
    anycast_dst_id: int | None = None
    sub_arg: bytes | None = None


def parse_action_args(
    sender_id: int,
    tpl_id: int,
    btn_id: int,
    arg_bytes: bytes,
    local_schemas: Mapping[tuple[int, int], ActionSchema],
) -> ParsedAction:
    if not UNICAST_MIN <= sender_id <= UNICAST_MAX:
        raise ValueError("DROP_BAD_ID: sender_id must be unicast")
    if not 0 <= tpl_id <= 0xFF or not 0 <= btn_id <= 0xFF or len(arg_bytes) != 8:
        raise ValueError("invalid action tuple or arg_bytes length")
    schema = local_schemas.get((tpl_id, btn_id))
    if schema is None or (schema.tpl_id, schema.btn_id) != (tpl_id, btn_id):
        raise ValueError("DROP_PREREQ_MISMATCH: no local action schema")

    if schema.profile is Profile.OPAQUE_ARG_V1:
        return ParsedAction(sender_id, tpl_id, btn_id, schema.profile,
                            opaque_arg=bytes(arg_bytes))
    if schema.profile is not Profile.ANYCAST_ACTION_V1:
        raise ValueError("unsupported local action profile")

    destination = int.from_bytes(arg_bytes[0:2], "big")
    if not ANYCAST_MIN <= destination <= ANYCAST_MAX:
        raise ValueError("DROP_BAD_ID: anycast destination outside service range")
    return ParsedAction(sender_id, tpl_id, btn_id, schema.profile,
                        anycast_dst_id=destination, sub_arg=bytes(arg_bytes[2:8]))


def route_anycast(
    action: ParsedAction,
    locally_registered_handlers: set[int],
    relay_eligible: bool,
) -> Route:
    if action.profile is not Profile.ANYCAST_ACTION_V1 or action.anycast_dst_id is None:
        raise ValueError("route_anycast requires a parsed anycast action")
    if action.anycast_dst_id in locally_registered_handlers:
        return Route.LOCAL_HANDLER
    if relay_eligible:
        return Route.FORWARD_UNCHANGED
    return Route.DROP_PREREQ_MISMATCH
