#ifndef RP13_SIPHASH24_H
#define RP13_SIPHASH24_H
#include <stdint.h>
#include <stddef.h>

static inline uint64_t rp13_sh_rotl64(uint64_t x, unsigned b) {
    return (x << b) | (x >> (64u - b));
}
static inline uint64_t rp13_sh_rd_le64(const uint8_t *p) {
    return ((uint64_t)p[0]) | ((uint64_t)p[1] << 8) |
           ((uint64_t)p[2] << 16) | ((uint64_t)p[3] << 24) |
           ((uint64_t)p[4] << 32) | ((uint64_t)p[5] << 40) |
           ((uint64_t)p[6] << 48) | ((uint64_t)p[7] << 56);
}
#define RP13_SH_ROUND() do { \
    v0 += v1; v1 = rp13_sh_rotl64(v1, 13); v1 ^= v0; v0 = rp13_sh_rotl64(v0, 32); \
    v2 += v3; v3 = rp13_sh_rotl64(v3, 16); v3 ^= v2; \
    v0 += v3; v3 = rp13_sh_rotl64(v3, 21); v3 ^= v0; \
    v2 += v1; v1 = rp13_sh_rotl64(v1, 17); v1 ^= v2; v2 = rp13_sh_rotl64(v2, 32); \
} while (0)

/* key must point to 16 bytes; msg may be NULL only when len == 0. */
static inline int rp13_siphash24_le(const uint8_t key[16], const uint8_t *msg,
                                    size_t len, uint8_t out_le[8]) {
    if (!key || !out_le || (!msg && len != 0)) return -1;
    uint64_t k0 = rp13_sh_rd_le64(key), k1 = rp13_sh_rd_le64(key + 8);
    uint64_t v0 = 0x736f6d6570736575ULL ^ k0;
    uint64_t v1 = 0x646f72616e646f6dULL ^ k1;
    uint64_t v2 = 0x6c7967656e657261ULL ^ k0;
    uint64_t v3 = 0x7465646279746573ULL ^ k1;
    size_t full = len & ~(size_t)7u;
    for (size_t i = 0; i < full; i += 8) {
        uint64_t m = rp13_sh_rd_le64(msg + i);
        v3 ^= m; RP13_SH_ROUND(); RP13_SH_ROUND(); v0 ^= m;
    }
    const uint8_t *tail = msg ? msg + full : NULL;
    uint64_t last = ((uint64_t)(len & 0xffu)) << 56;
    for (size_t i = 0; i < (len & 7u); ++i) last |= (uint64_t)tail[i] << (8u * i);
    v3 ^= last; RP13_SH_ROUND(); RP13_SH_ROUND(); v0 ^= last; v2 ^= 0xffULL;
    RP13_SH_ROUND(); RP13_SH_ROUND(); RP13_SH_ROUND(); RP13_SH_ROUND();
    uint64_t h = v0 ^ v1 ^ v2 ^ v3;
    for (unsigned i = 0; i < 8; ++i) out_le[i] = (uint8_t)(h >> (8u * i));
    return 0;
}
#undef RP13_SH_ROUND
#endif
