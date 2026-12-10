#ifndef RP13E_SRR1_SEMANTIC_H
#define RP13E_SRR1_SEMANTIC_H
#include <stddef.h>
#include <stdint.h>
#define SRR1_BUNDLE_HEADER_SIZE 16u
#define SRR1_BUNDLE_RECORD_SIZE 12u
#define SRR1_SEMANTIC_MAX_DEFINITIONS 128u
#define SRR1_KIND_SENSOR 1u
#define SRR1_KIND_ACTION 2u
#define SRR1_KIND_TRANSITION 3u
#define SRR1_KIND_HANDLER 4u
typedef struct { uint16_t id; uint8_t kind,flags; uint16_t a,b,c,d; } srr1_definition_t;
typedef struct { uint16_t state,event,definition_id; } srr1_transition_index_t;
typedef struct { uint16_t action,capability,definition_id; } srr1_handler_index_t;
typedef struct {
 srr1_definition_t definitions[SRR1_SEMANTIC_MAX_DEFINITIONS];
 srr1_transition_index_t transitions[SRR1_SEMANTIC_MAX_DEFINITIONS];
 srr1_handler_index_t handlers[SRR1_SEMANTIC_MAX_DEFINITIONS];
 size_t definition_count,transition_count,handler_count;
} srr1_semantic_registry_t;
typedef int (*srr1_bundle_read_fn)(size_t offset,void *out,size_t length,void *ctx);
int srr1_semantic_load(srr1_bundle_read_fn read_at,void *ctx,size_t payload_length,srr1_semantic_registry_t *out);
const srr1_definition_t *srr1_semantic_get(const srr1_semantic_registry_t *,uint16_t id);
const srr1_transition_index_t *srr1_semantic_transition(const srr1_semantic_registry_t *,uint16_t state,uint16_t event);
const srr1_handler_index_t *srr1_semantic_handler(const srr1_semantic_registry_t *,uint16_t action,uint16_t capability);
#endif
