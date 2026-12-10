#ifndef SRR1_PEER_SODIUM_H
#define SRR1_PEER_SODIUM_H
#include "srr1_peer_session.h"
typedef int (*srr1_peer_key_lookup_fn)(uint32_t peer_id,uint8_t public_key[32],void *ctx);
typedef struct { srr1_peer_key_lookup_fn lookup; void *lookup_ctx; } srr1_peer_sodium_context_t;
int srr1_peer_sodium_provider(srr1_peer_crypto_t *out,srr1_peer_sodium_context_t *ctx,
    srr1_peer_key_lookup_fn lookup,void *lookup_ctx);
#endif
