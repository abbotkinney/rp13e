#include "anycast_kernel_adapter.h"
#include <string.h>

rp13e_error_t rp13e_parse_action(
    uint16_t sender_id, uint8_t tpl_id, uint8_t btn_id,
    const uint8_t *arg_bytes, size_t arg_len,
    const rp13e_action_schema_t *schemas, size_t schema_count,
    rp13e_parsed_action_t *out) {
    size_t i;
    uint8_t profile = 0u;
    if (sender_id < 0x0001u || sender_id > 0xFEFFu) return RP13E_DROP_BAD_ID;
    if (arg_bytes == NULL || out == NULL || arg_len != 8u || (schema_count > 0u && schemas == NULL)) return RP13E_INVALID_ACTION;
    for (i = 0; i < schema_count; ++i) {
        if (schemas[i].tpl_id == tpl_id && schemas[i].btn_id == btn_id) {
            profile = schemas[i].profile;
            break;
        }
    }
    if (profile == 0u) return RP13E_DROP_PREREQ_MISMATCH;
    if (profile != RP13E_PROFILE_OPAQUE_ARG_V1 && profile != RP13E_PROFILE_ANYCAST_ACTION_V1)
        return RP13E_INVALID_PROFILE;

    (void)memset(out, 0, sizeof(*out));
    out->sender_id = sender_id;
    out->tpl_id = tpl_id;
    out->btn_id = btn_id;
    out->profile = profile;
    if (profile == RP13E_PROFILE_OPAQUE_ARG_V1) {
        (void)memcpy(out->opaque_arg, arg_bytes, 8u);
        return RP13E_OK;
    }
    out->anycast_dst_id = (uint16_t)(((uint16_t)arg_bytes[0] << 8) | arg_bytes[1]);
    if (out->anycast_dst_id < 0xFF00u || out->anycast_dst_id > 0xFFFEu)
        return RP13E_DROP_BAD_ID;
    (void)memcpy(out->sub_arg, arg_bytes + 2, 6u);
    return RP13E_OK;
}

rp13e_route_t rp13e_route_anycast(
    const rp13e_parsed_action_t *action,
    const uint16_t *registered_handlers, size_t handler_count,
    int relay_eligible) {
    size_t i;
    if (action == NULL || action->profile != RP13E_PROFILE_ANYCAST_ACTION_V1 || (handler_count > 0u && registered_handlers == NULL))
        return RP13E_ROUTE_INVALID;
    for (i = 0; i < handler_count; ++i) {
        if (registered_handlers != NULL && registered_handlers[i] == action->anycast_dst_id)
            return RP13E_ROUTE_LOCAL_HANDLER;
    }
    return relay_eligible ? RP13E_ROUTE_FORWARD_UNCHANGED : RP13E_ROUTE_DROP_PREREQ_MISMATCH;
}
