#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define RPFS_HEADER 12u
#define RPFS_RECORD 8u
#define RPFS_MAX 1024u

typedef struct {
    uint8_t current_state, event_id, next_state, variant_id;
    uint16_t action_id, action_arg;
} rpfs_transition;

static uint16_t be16(const uint8_t *p) {
    return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}

/* Bitsets are local compiled registries: 256 variant bits and 65536 action bits.
 * Action zero is the protocol-defined no-op. No code is loaded from the blob. */
static int rpfs_validate(const uint8_t *b, size_t n,
                         const uint8_t variants[32], const uint8_t actions[8192]) {
    size_t count, i;
    uint16_t prev_state = 0, prev_event = 0;
    if (b == NULL || variants == NULL || actions == NULL || n < RPFS_HEADER) return 0;
    if (memcmp(b, "RPFS", 4u) != 0 || b[4] != 1u || b[5] != 0u) return 0;
    count = be16(b + 6u);
    if (count < 1u || count > RPFS_MAX || n != RPFS_HEADER + count * RPFS_RECORD) return 0;
    for (i = 0; i < count; ++i) {
        const uint8_t *r = b + RPFS_HEADER + i * RPFS_RECORD;
        const uint16_t action = be16(r + 4u);
        const unsigned vbyte = (unsigned)r[3] >> 3;
        const unsigned vbit = (unsigned)r[3] & 7u;
        const unsigned abyte = (unsigned)action >> 3;
        const unsigned abit = (unsigned)action & 7u;
        if ((variants[vbyte] & (uint8_t)(1u << vbit)) == 0u) return 0;
        if (action != 0u && (actions[abyte] & (uint8_t)(1u << abit)) == 0u) return 0;
        if (i != 0u) {
            if (r[0] < (uint8_t)(prev_state >> 8) ||
                (r[0] == (uint8_t)(prev_state >> 8) && r[1] <= (uint8_t)prev_event)) return 0;
        }
        prev_state = (uint16_t)((uint16_t)r[0] << 8);
        prev_event = r[1];
    }
    return 1;
}

static int rpfs_lookup(const uint8_t *b, size_t n, uint8_t state,
                       uint8_t event, rpfs_transition *out) {
    size_t lo = 0u, hi, count;
    if (b == NULL || out == NULL || n < RPFS_HEADER) return 0;
    count = be16(b + 6u);
    if (count < 1u || count > RPFS_MAX || n != RPFS_HEADER + count * RPFS_RECORD) return 0;
    hi = count;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2u;
        const uint8_t *r = b + RPFS_HEADER + mid * RPFS_RECORD;
        if (r[0] < state || (r[0] == state && r[1] < event)) lo = mid + 1u;
        else hi = mid;
    }
    if (lo >= count) return 0;
    {
        const uint8_t *r = b + RPFS_HEADER + lo * RPFS_RECORD;
        if (r[0] != state || r[1] != event) return 0;
        out->current_state = r[0]; out->event_id = r[1];
        out->next_state = r[2]; out->variant_id = r[3];
        out->action_id = be16(r + 4u); out->action_arg = be16(r + 6u);
    }
    return 1;
}

int main(int argc, char **argv) {
    uint8_t *blob, variants[32] = {0}, actions[8192] = {0};
    long size;
    FILE *f;
    rpfs_transition t;
    assert(argc == 2);
    f = fopen(argv[1], "rb"); assert(f != NULL);
    assert(fseek(f, 0, SEEK_END) == 0); size = ftell(f); assert(size > 0);
    assert(fseek(f, 0, SEEK_SET) == 0);
    blob = (uint8_t *)malloc((size_t)size); assert(blob != NULL);
    assert(fread(blob, 1u, (size_t)size, f) == (size_t)size); assert(fclose(f) == 0);
    variants[0] = 0x03u; variants[16] = 0x01u; /* installed variants 0,1,128 */
    actions[0] = 0x02u; /* primitive action ID 1 */
    assert(rpfs_validate(blob, (size_t)size, variants, actions));
    assert(rpfs_lookup(blob, (size_t)size, 0u, 0x22u, &t));
    assert(t.next_state == 1u && t.variant_id == 1u && t.action_id == 1u && t.action_arg == 7u);
    assert(!rpfs_lookup(blob, (size_t)size, 9u, 0x22u, &t));
    blob[5] = 1u; assert(!rpfs_validate(blob, (size_t)size, variants, actions));
    free(blob);
    puts("RPFS C99 structural and lookup tests passed");
    return 0;
}
