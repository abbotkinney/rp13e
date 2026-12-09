#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

/* Independent allocation-free structural validator. Digest verification is
 * intentionally delegated to the BLAKE2s implementation/profile layer. */
static int rprl_validate(const uint8_t *b, size_t n) {
    size_t i;
    if (b == NULL || n != 524u) return 0;
    if (memcmp(b, "RPRL", 4u) != 0 || b[4] != 1u || b[5] != 32u) return 0;
    if (b[6] != 0u || b[7] != 0u) return 0;
    for (i = 0; i < 32u; ++i) {
        const size_t o = 12u + i * 16u;
        const uint8_t id = b[o], flags = b[o + 1u];
        const uint16_t lease = (uint16_t)(((uint16_t)b[o + 4u] << 8) | b[o + 5u]);
        const uint16_t lock_ttl = (uint16_t)(((uint16_t)b[o + 6u] << 8) | b[o + 7u]);
        if ((flags & 0xF0u) != 0u) return 0;
        if (id != 0u && lease == 0u) return 0;
        if (id != 0u && (flags & 0x04u) != 0u && lock_ttl == 0u) return 0;
    }
    return 1;
}

int main(void) {
    uint8_t fixture[524] = { 'R','P','R','L',1,32,0,0 };
    assert(rprl_validate(fixture, sizeof fixture));
    fixture[12u + 16u + 1u] = 0x10u;
    assert(!rprl_validate(fixture, sizeof fixture));
    fixture[12u + 16u + 1u] = 0u;
    fixture[6] = 1u;
    assert(!rprl_validate(fixture, sizeof fixture));
    assert(!rprl_validate(fixture, sizeof fixture - 1u));
    puts("RPRL C99 structural tests passed");
    return 0;
}
