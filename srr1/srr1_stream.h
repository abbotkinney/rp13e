#ifndef RP13E_SRR1_STREAM_H
#define RP13E_SRR1_STREAM_H
#include "srr1_transport.h"
#include "srr1.h"
typedef struct {
 int (*begin)(void *ctx,uint32_t sequence,uint32_t total_length,const uint8_t digest[32],const uint8_t signature[64]);
 int (*write)(void *ctx,uint32_t offset,const uint8_t *data,size_t length);
 int (*finish)(void *ctx);
 void (*abort)(void *ctx);
 void *ctx;
} srr1_stream_sink_t;
/* Receives exactly total_length bytes in monotonically increasing offset order.
 * Sink begin/write/finish owns incremental digest/signature validation and
 * atomic commit; abort is called on every incomplete or malformed transfer. */
typedef struct { srr1_stream_install_t install; const srr1_storage_t *storage; const srr1_hash_provider_t *hash; srr1_verify_fn verify; void *crypto_ctx; } srr1_flash_stream_sink_t;
int srr1_flash_stream_sink_init(srr1_flash_stream_sink_t *,const srr1_storage_t *,const srr1_hash_provider_t *,srr1_verify_fn,void *,srr1_stream_sink_t *);
int srr1_transport_receive_bundle(const srr1_transport_t *,const srr1_stream_sink_t *,
 uint32_t sequence,uint32_t total_length,const uint8_t digest[32],
 const uint8_t signature[64],uint32_t timeout_ms);
#endif
