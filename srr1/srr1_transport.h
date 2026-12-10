#ifndef RP13E_SRR1_TRANSPORT_H
#define RP13E_SRR1_TRANSPORT_H
#include <stddef.h>
#include <stdint.h>
#define SRR1_TRANSPORT_MAX_FRAME 272u
typedef struct {
 int (*send)(void *ctx,const uint8_t *frame,size_t length);
 int (*receive)(void *ctx,uint8_t *frame,size_t capacity,size_t *length,uint32_t timeout_ms);
 void *ctx;
} srr1_transport_t;
/* Transport contract: preserve frame boundaries, report exact lengths, return
 * negative on link failure and never silently truncate. Authentication and
 * peer identity binding are supplied by the concrete transport/session. */
struct srr1_node;
int srr1_transport_send_hello(const srr1_transport_t *,const struct srr1_node *);
int srr1_transport_send_node_manifest(const srr1_transport_t *,const struct srr1_node *);
int srr1_transport_send_chunk(const srr1_transport_t *,uint32_t offset,const uint8_t *,size_t);
int srr1_transport_parse_chunk(const uint8_t *,size_t,uint32_t *,const uint8_t **,size_t *);
#endif
