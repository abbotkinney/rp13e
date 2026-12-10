#ifndef RP13E_SRR1_H
#define RP13E_SRR1_H
#include <stddef.h>
#include <stdint.h>
#define SRR1_MAX_OPCODE 0x3Fu
#define SRR1_INSTRUCTION_SIZE 8u
#define SRR1_SLOT_MAGIC 0x53525231u
#define SRR1_SLOT_HEADER_SIZE 116u
#define SRR1_STORAGE_CHUNK_SIZE 256u
typedef struct { uint8_t opcode; uint16_t sensor_id; uint8_t op; int16_t threshold; uint16_t action_id; } srr1_instruction_t;
typedef struct { uint32_t sequence,payload_len; uint8_t digest[32],signature[64]; uint32_t payload_crc32; } srr1_manifest_info_t;
typedef int (*srr1_authorize_fn)(uint8_t,uint16_t,void*);
typedef int (*srr1_verify_fn)(const uint8_t*,size_t,const uint8_t[64],void*);
typedef struct { int(*init)(void*); int(*update)(const uint8_t*,size_t,void*); int(*final)(uint8_t[32],void*); } srr1_hash_provider_t;
typedef struct { int(*read_slot)(unsigned,size_t,void*,size_t,void*); int(*erase_slot)(unsigned,void*); int(*write_slot)(unsigned,size_t,const void*,size_t,void*); int(*flush_slot)(unsigned,void*); void*ctx; size_t slot_capacity; } srr1_storage_t;
typedef struct { const srr1_storage_t *storage; const srr1_hash_provider_t *hash; srr1_verify_fn verify; void *crypto_ctx; uint32_t sequence,total_length,expected_offset,crc_state; uint8_t digest[32],signature[64],tail[4]; size_t tail_length; unsigned target_slot; int active; } srr1_stream_install_t;
int srr1_encode(const srr1_instruction_t*,uint8_t[8]);
int srr1_decode(const uint8_t[8],srr1_instruction_t*);
int srr1_compare(int32_t,uint8_t,int16_t);
int srr1_authorized_dispatch(const srr1_instruction_t*,srr1_authorize_fn,void*);
uint32_t srr1_crc32(const uint8_t*,size_t);
int srr1_install_manifest(const srr1_storage_t*,uint32_t,const uint8_t*,size_t,const uint8_t[32],const uint8_t[64],const srr1_hash_provider_t*,srr1_verify_fn,void*,unsigned*);
int srr1_stream_install_begin(srr1_stream_install_t *,const srr1_storage_t *,uint32_t,uint32_t,const uint8_t[32],const uint8_t[64],const srr1_hash_provider_t *,srr1_verify_fn,void *);
int srr1_stream_install_write(srr1_stream_install_t *,uint32_t,const uint8_t *,size_t);
int srr1_stream_install_finish(srr1_stream_install_t *);
void srr1_stream_install_abort(srr1_stream_install_t *);
int srr1_load_manifest(const srr1_storage_t*,const srr1_hash_provider_t*,srr1_verify_fn,void*,unsigned*,srr1_manifest_info_t*);
#endif
