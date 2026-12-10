#ifndef RP13E_SRR1_NODE_H
#define RP13E_SRR1_NODE_H
#include "srr1.h"
#include "srr1_semantic.h"
#define SRR1_NODE_HELLO_SIZE 48u
#define SRR1_NODE_PROTOCOL_MAJOR 1u
#define SRR1_NODE_CHUNK_SIZE SRR1_STORAGE_CHUNK_SIZE
typedef struct { uint8_t protocol_major; uint32_t sequence; uint32_t payload_len; uint8_t digest[32]; } srr1_node_hello_t;
typedef enum { SRR1_PEER_PROTOCOL_MISMATCH=-2, SRR1_PEER_CONFLICT=-1, SRR1_PEER_SHARED_DICTIONARY=0, SRR1_PEER_REQUEST_MANIFEST=1, SRR1_PEER_LOCAL_AHEAD=2 } srr1_peer_decision_t;
typedef int (*srr1_node_peer_authorize_fn)(const srr1_node_hello_t *, void *);
typedef int (*srr1_node_chunk_fn)(uint32_t, const uint8_t *, size_t, void *);
typedef struct srr1_node { const srr1_storage_t *storage; const srr1_hash_provider_t *hash; srr1_verify_fn verify; void *crypto_ctx; int has_manifest; unsigned active_slot; srr1_manifest_info_t manifest; } srr1_node_t;
int srr1_node_boot(srr1_node_t *, const srr1_storage_t *, const srr1_hash_provider_t *, srr1_verify_fn, void *);
int srr1_node_make_hello(const srr1_node_t *, uint8_t[SRR1_NODE_HELLO_SIZE]);
int srr1_node_parse_hello(const uint8_t[SRR1_NODE_HELLO_SIZE], srr1_node_hello_t *);
srr1_peer_decision_t srr1_node_compare_peer(const srr1_node_t *, const srr1_node_hello_t *);
int srr1_node_export(const srr1_node_t *, srr1_node_chunk_fn, void *);
int srr1_node_load_semantics(const srr1_node_t *,srr1_semantic_registry_t *);
int srr1_node_accept_manifest(srr1_node_t *, const srr1_node_hello_t *, const uint8_t *, size_t, const uint8_t[64], srr1_node_peer_authorize_fn, void *);
#endif
