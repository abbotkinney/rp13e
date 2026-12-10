#include "srr1_node.h"
#include <string.h>
#define NODE_MAGIC 0x53524831u
#define NODE_HEADER_OFFSET SRR1_SLOT_HEADER_SIZE
static uint32_t get32(const uint8_t *p) { return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3]; }
static void put32(uint8_t *p,uint32_t v) { p[0]=(uint8_t)(v>>24);p[1]=(uint8_t)(v>>16);p[2]=(uint8_t)(v>>8);p[3]=(uint8_t)v; }
int srr1_node_boot(srr1_node_t *n,const srr1_storage_t *s,const srr1_hash_provider_t *h,srr1_verify_fn v,void *c) {
 int r;if(!n||!s||!h||!v)return -1;memset(n,0,sizeof(*n));n->storage=s;n->hash=h;n->verify=v;n->crypto_ctx=c;
 r=srr1_load_manifest(s,h,v,c,&n->active_slot,&n->manifest);if(r<0)return -2;n->has_manifest=(r==1);return r;
}
int srr1_node_make_hello(const srr1_node_t *n,uint8_t w[SRR1_NODE_HELLO_SIZE]) {
 if(!n||!w) return -1;
 memset(w,0,SRR1_NODE_HELLO_SIZE);
 put32(w,NODE_MAGIC);
 w[4]=SRR1_NODE_PROTOCOL_MAJOR;
 if(n->has_manifest){put32(w+8,n->manifest.sequence);put32(w+12,n->manifest.payload_len);memcpy(w+16,n->manifest.digest,32);}return 0;
}
int srr1_node_parse_hello(const uint8_t w[SRR1_NODE_HELLO_SIZE],srr1_node_hello_t *h) {
 size_t i;if(!w||!h||get32(w)!=NODE_MAGIC||w[4]!=SRR1_NODE_PROTOCOL_MAJOR||w[5]||w[6]||w[7])return -1;
 h->protocol_major=w[4];h->sequence=get32(w+8);h->payload_len=get32(w+12);memcpy(h->digest,w+16,32);
 if((h->sequence==0)!=(h->payload_len==0)) return -1;
 if(h->sequence==0){for(i=0;i<32;i++){if(h->digest[i]) return -1;}}
 return 0;
}
srr1_peer_decision_t srr1_node_compare_peer(const srr1_node_t *n,const srr1_node_hello_t *r) {
 if(!n||!r||r->protocol_major!=SRR1_NODE_PROTOCOL_MAJOR)return SRR1_PEER_PROTOCOL_MISMATCH;
 if(!n->has_manifest)return r->sequence?SRR1_PEER_REQUEST_MANIFEST:(r->payload_len==0?SRR1_PEER_SHARED_DICTIONARY:SRR1_PEER_CONFLICT);
 if(r->sequence==n->manifest.sequence)return (r->payload_len==n->manifest.payload_len&&memcmp(r->digest,n->manifest.digest,32)==0)?SRR1_PEER_SHARED_DICTIONARY:SRR1_PEER_CONFLICT;
 return r->sequence>n->manifest.sequence?SRR1_PEER_REQUEST_MANIFEST:SRR1_PEER_LOCAL_AHEAD;
}
int srr1_node_export(const srr1_node_t *n,srr1_node_chunk_fn emit,void *ec) {
 srr1_manifest_info_t v;unsigned slot;int r;uint8_t b[SRR1_NODE_CHUNK_SIZE];size_t off=0;
 if(!n||!n->has_manifest||!n->storage||!n->storage->read_slot||!emit)return -1;
 r=srr1_load_manifest(n->storage,n->hash,n->verify,n->crypto_ctx,&slot,&v);
 if(r!=1||slot!=n->active_slot||v.sequence!=n->manifest.sequence||memcmp(v.digest,n->manifest.digest,32))return -2;
 while(off<v.payload_len){size_t z=(size_t)v.payload_len-off;if(z>sizeof(b))z=sizeof(b);
  if(n->storage->read_slot(slot,NODE_HEADER_OFFSET+off,b,z,n->storage->ctx))return -3;
  if(emit((uint32_t)off,b,z,ec))return -4;
  off+=z;
 }return 0;
}

static int node_bundle_read(size_t offset,void *out,size_t length,void *opaque) {
 const srr1_node_t *n=(const srr1_node_t *)opaque;
 if(!n||!n->has_manifest||!n->storage||!n->storage->read_slot||
    offset>n->manifest.payload_len||length>n->manifest.payload_len-offset)return -1;
 return n->storage->read_slot(n->active_slot,SRR1_SLOT_HEADER_SIZE+offset,out,length,n->storage->ctx);
}
int srr1_node_load_semantics(const srr1_node_t *n,srr1_semantic_registry_t *registry) {
 if(!n||!n->has_manifest||!registry)return -1;
 return srr1_semantic_load(node_bundle_read,(void *)n,n->manifest.payload_len,registry);
}
\nint srr1_node_accept_manifest(srr1_node_t *n,const srr1_node_hello_t *r,const uint8_t *p,size_t len,const uint8_t sig[64],srr1_node_peer_authorize_fn auth,void *pc) {
 uint8_t d[32];size_t off=0;int result;
 if(!n||!r||!p||!sig||!auth||!n->storage||!n->hash||!n->verify||r->protocol_major!=SRR1_NODE_PROTOCOL_MAJOR||r->sequence==0||r->payload_len!=len||!auth(r,pc))return -1;
 if(n->has_manifest&&r->sequence<=n->manifest.sequence)return -2;
 if(n->hash->init(n->crypto_ctx))return -3;
 while(off<len){size_t z=len-off;if(z>SRR1_STORAGE_CHUNK_SIZE)z=SRR1_STORAGE_CHUNK_SIZE;if(n->hash->update(p+off,z,n->crypto_ctx))return -3;off+=z;}
 if(n->hash->final(d,n->crypto_ctx)) return -3;
 if(memcmp(d,r->digest,32)) return -4;
 result=srr1_install_manifest(n->storage,r->sequence,p,len,r->digest,sig,n->hash,n->verify,n->crypto_ctx,&n->active_slot);
 if(result!=1) return -5;
 n->has_manifest=1;
 return srr1_load_manifest(n->storage,n->hash,n->verify,n->crypto_ctx,&n->active_slot,&n->manifest)==1?1:-6;
}
