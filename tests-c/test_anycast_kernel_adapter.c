#include "anycast_kernel_adapter.h"
#include "generated_anycast_vectors.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    size_t i;
    for (i = 0; i < sizeof(anycast_vectors) / sizeof(anycast_vectors[0]); ++i) {
        const anycast_vector_t *v = &anycast_vectors[i];
        rp13e_action_schema_t schema;
        rp13e_parsed_action_t parsed;
        const rp13e_action_schema_t *schemas = NULL;
        size_t schema_count = 0u;
        rp13e_error_t error;
        if (v->profile != 0u) {
            schema.tpl_id = v->tpl_id;
            schema.btn_id = v->btn_id;
            schema.profile = v->profile;
            schemas = &schema;
            schema_count = 1u;
        }
        error = rp13e_parse_action(v->sender_id, v->tpl_id, v->btn_id,
            v->args, 8u, schemas, schema_count, &parsed);
        assert((int)error == v->expected_error);
        if (error == RP13E_OK && v->expected_kind == 0u) {
            assert(memcmp(parsed.opaque_arg, v->expected_opaque, 8u) == 0);
        } else if (error == RP13E_OK && v->expected_kind == 1u) {
            assert(parsed.anycast_dst_id == v->expected_destination);
            assert(memcmp(parsed.sub_arg, v->expected_sub_arg, 6u) == 0);
            assert((int)rp13e_route_anycast(&parsed, v->handlers,
                v->handler_count, v->relay_eligible) == v->expected_route);
        }
    }
    puts("RP-13E C99 anycast vectors: PASS");
    return 0;
}
