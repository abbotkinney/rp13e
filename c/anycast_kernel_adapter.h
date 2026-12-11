#ifndef RP13E_ANYCAST_KERNEL_ADAPTER_H
#define RP13E_ANYCAST_KERNEL_ADAPTER_H
#include <stddef.h>
#include <stdint.h>

#define RP13E_PROFILE_OPAQUE_ARG_V1 1u
#define RP13E_PROFILE_ANYCAST_ACTION_V1 2u

typedef struct {
    uint8_t tpl_id;
    uint8_t btn_id;
    uint8_t profile;
} rp13e_action_schema_t;

typedef struct {
    uint16_t sender_id;
    uint8_t tpl_id;
    uint8_t btn_id;
    uint8_t profile;
    uint8_t opaque_arg[8];
    uint16_t anycast_dst_id;
    uint8_t sub_arg[6];
} rp13e_parsed_action_t;

typedef enum {
    RP13E_OK = 0,
    RP13E_DROP_BAD_ID = 1,
    RP13E_INVALID_ACTION = 2,
    RP13E_DROP_PREREQ_MISMATCH = 3,
    RP13E_INVALID_PROFILE = 4
} rp13e_error_t;

typedef enum {
    RP13E_ROUTE_INVALID = 0,
    RP13E_ROUTE_LOCAL_HANDLER = 1,
    RP13E_ROUTE_FORWARD_UNCHANGED = 2,
    RP13E_ROUTE_DROP_PREREQ_MISMATCH = 3
} rp13e_route_t;

rp13e_error_t rp13e_parse_action(
    uint16_t sender_id, uint8_t tpl_id, uint8_t btn_id,
    const uint8_t *arg_bytes, size_t arg_len,
    const rp13e_action_schema_t *schemas, size_t schema_count,
    rp13e_parsed_action_t *out);

rp13e_route_t rp13e_route_anycast(
    const rp13e_parsed_action_t *action,
    const uint16_t *registered_handlers, size_t handler_count,
    int relay_eligible);

#endif
