#include "srr1.h"
#include <string.h>
#define OFF_MAGIC 0u
#define OFF_SEQUENCE 4u
#define OFF_LENGTH 8u
#define OFF_DIGEST 12u
#define OFF_SIGNATURE 44u
#define OFF_CRC 108u
#define OFF_COMMIT 112u
#define COMMIT_MARKER 0xa55aa55au
#define UNCOMMITTED_MARKER 0xffffffffu
static uint16_t rd16(const uint8_t*p){return(uint16_t)(((uint16_t)p[0]<<8)|p[1]);}
static void wr16(uint8_t*p,uint16_t v){p[0]=(uint8_t)(v>>8);p[1]=(uint8_t)v;}
static uint32_t rd32(const uint8_t*p){return((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static void wr32(uint8_t*p,uint32_t v){p[0]=(uint8_t)(v>>24);p[1]=(uint8_t)(v>>16);p[2]=(uint8_t)(v>>8);p[3]=(uint8_t)v;}
int srr1_encode(const srr1_instruction_t*x,uint8_t o[8]){if(!x||!o||x->opcode>63||!x->sensor_id||!x->action_id||x->op>5)return-1;o[0]=x->opcode;wr16(o+1,x->sensor_id);o[3]=x->op;wr16(o+4,(uint16_t)x->threshold);wr16(o+6,x->action_id);return 0;}
int srr1_decode(const uint8_t i[8],srr1_instruction_t*x){if(!i||!x)return-1;x->opcode=i[0];x->sensor_id=rd16(i+1);x->op=i[3];x->threshold=(int16_t)rd16(i+4);x->action_id=rd16(i+6);return(x->opcode<=63&&x->sensor_id&&x->action_id&&x->op<=5)?0:-1;}
int srr1_compare(int32_t v,uint8_t o,int16_t t){switch(o){case 0:return v==t;case 1:return v!=t;case 2:return v<t;case 3:return v<=t;case 4:return v>t;case 5:return v>=t;default:return-1;}}
int srr1_authorized_dispatch(const srr1_instruction_t*x,srr1_authorize_fn f,void*c){if(!x||!f||x->opcode>63||!x->sensor_id||!x->action_id||x->op>5)return-1;return f(x->opcode,x->action_id,c)?1:0;}
static uint32_t crc_update(uint32_t c,const uint8_t*p,size_t n){size_t i;unsigned k;for(i=0;i<n;i++){c^=p[i];for(k=0;k<8;k++)c=(c>>1)^((c&1u)?0xedb88320u:0u);}return c;}
uint32_t srr1_crc32(const uint8_t*p,size_t n){return crc_update(0xffffffffu,p,n)^0xffffffffu;}
static int hash_buffer(const srr1_hash_provider_t*h,const uint8_t*p,size_t n,uint8_t out[32],void*c){size_t off=0;if(!h||!h->init||!h->update||!h->final||h->init(c))return-1;while(off<n){size_t z=n-off;if(z>SRR1_STORAGE_CHUNK_SIZE)z=SRR1_STORAGE_CHUNK_SIZE;if(h->update(p+off,z,c))return-1;off+=z;}return h->final(out,c)?-1:0;}
static void signed_message(uint32_t seq,uint32_t len,const uint8_t d[32],uint8_t m[40]){wr32(m,seq);wr32(m+4,len);memcpy(m+8,d,32);}
static int valid(const srr1_storage_t*s,unsigned slot,srr1_manifest_info_t*out,const srr1_hash_provider_t*hash,srr1_verify_fn verify,void*ctx,int allow_uncommitted){
 uint8_t h[SRR1_SLOT_HEADER_SIZE],buf[SRR1_STORAGE_CHUNK_SIZE],actual[32],msg[40];uint32_t len,crc=0xffffffffu;size_t off=0;
 if(s->read_slot(slot,0,h,sizeof(h),s->ctx))return-1;
 if(rd32(h+OFF_MAGIC)!=SRR1_SLOT_MAGIC||(rd32(h+OFF_COMMIT)!=COMMIT_MARKER&&!(allow_uncommitted&&rd32(h+OFF_COMMIT)==UNCOMMITTED_MARKER)))return 0;
 len=rd32(h+OFF_LENGTH);{size_t pad=(4u-(len&3u))&3u;if(!len||s->slot_capacity<sizeof(h)||len>s->slot_capacity-sizeof(h)||pad>s->slot_capacity-sizeof(h)-len)return 0;}
 if(!hash||!hash->init||!hash->update||!hash->final||hash->init(ctx))return-1;
 while(off<len){size_t n=(size_t)(len-off);if(n>sizeof(buf))n=sizeof(buf);if(s->read_slot(slot,sizeof(h)+off,buf,n,s->ctx)||hash->update(buf,n,ctx))return-1;crc=crc_update(crc,buf,n);off+=n;}
 if((crc^0xffffffffu)!=rd32(h+OFF_CRC))return 0;
 if(hash->final(actual,ctx))return-1;
 if(memcmp(actual,h+OFF_DIGEST,32))return 0;
 signed_message(rd32(h+OFF_SEQUENCE),len,h+OFF_DIGEST,msg);
 if(!verify||!verify(msg,sizeof(msg),h+OFF_SIGNATURE,ctx))return 0;
 if(out){out->sequence=rd32(h+OFF_SEQUENCE);out->payload_len=len;memcpy(out->digest,h+OFF_DIGEST,32);memcpy(out->signature,h+OFF_SIGNATURE,64);out->payload_crc32=rd32(h+OFF_CRC);}
 return 1;
}
int srr1_load_manifest(const srr1_storage_t*s,const srr1_hash_provider_t*h,srr1_verify_fn v,void*c,unsigned*a,srr1_manifest_info_t*out){
 srr1_manifest_info_t x,y;int vx,vy;unsigned n;if(!s||!s->read_slot||!h||!v||!a||!out)return-1;
 vx=valid(s,0,&x,h,v,c,0);if(vx<0)return-1;
 vy=valid(s,1,&y,h,v,c,0);if(vy<0)return-1;
 if(!vx&&!vy)return 0;
 n=(!vy||(vx&&x.sequence>=y.sequence))?0u:1u;*a=n;*out=n?y:x;return 1;
}
int srr1_install_manifest(const srr1_storage_t*s,uint32_t seq,const uint8_t*p,size_t n,const uint8_t d[32],const uint8_t sig[64],const srr1_hash_provider_t*h,srr1_verify_fn v,void*c,unsigned*a){
 srr1_manifest_info_t old,check;unsigned active=0,target;int have;uint8_t actual[32],msg[40],head[SRR1_SLOT_HEADER_SIZE],buf[SRR1_STORAGE_CHUNK_SIZE];size_t off,padded,pad;
 if(!s||!s->read_slot||!s->erase_slot||!s->write_slot||!s->flush_slot||!p||!n||n>UINT32_MAX||s->slot_capacity<sizeof(head)||!d||!sig||!h||!v||!a)return-1;
 pad=(4u-(n&3u))&3u;if(n>SIZE_MAX-pad)return-1;padded=n+pad;if(padded>s->slot_capacity-sizeof(head))return-1;
 if(hash_buffer(h,p,n,actual,c)||memcmp(actual,d,32))return-2;
 have=srr1_load_manifest(s,h,v,c,&active,&old);if(have<0)return-3;
 if(have&&seq<=old.sequence)return-4;
 target=have?(active^1u):0u;signed_message(seq,(uint32_t)n,d,msg);if(!v(msg,sizeof(msg),sig,c))return-5;
 memset(head,0xff,sizeof(head));wr32(head+OFF_MAGIC,SRR1_SLOT_MAGIC);wr32(head+OFF_SEQUENCE,seq);wr32(head+OFF_LENGTH,(uint32_t)n);memcpy(head+OFF_DIGEST,d,32);memcpy(head+OFF_SIGNATURE,sig,64);wr32(head+OFF_CRC,srr1_crc32(p,n));
 if(s->erase_slot(target,s->ctx)||s->write_slot(target,0,head,sizeof(head),s->ctx))return-6;
 off=0;while(off<padded){size_t z=padded-off,copy=off<n?n-off:0;if(z>sizeof(buf))z=sizeof(buf);if(copy>z)copy=z;memset(buf,0xff,z);if(copy)memcpy(buf,p+off,copy);if(s->write_slot(target,sizeof(head)+off,buf,z,s->ctx))return-6;off+=z;}
 if(s->flush_slot(target,s->ctx))return-7;
 {int check_result=valid(s,target,&check,h,v,c,1);if(check_result!=1)return-7;}
 {uint8_t marker[4];wr32(marker,COMMIT_MARKER);if(s->write_slot(target,OFF_COMMIT,marker,sizeof(marker),s->ctx)||s->flush_slot(target,s->ctx))return-8;}
 if(valid(s,target,&check,h,v,c,0)!=1)return-9;
 *a=target;return 1;
}

int srr1_stream_install_begin(srr1_stream_install_t *st,const srr1_storage_t *s,uint32_t seq,uint32_t total_length,
 const uint8_t digest[32],const uint8_t sig[64],const srr1_hash_provider_t *hash,srr1_verify_fn verify,void *ctx) {
 srr1_manifest_info_t old;unsigned active=0;int have;uint8_t head[SRR1_SLOT_HEADER_SIZE],msg[40];
 if(!st||!s||!total_length||total_length>s->slot_capacity-SRR1_SLOT_HEADER_SIZE-3u||!s->read_slot||!s->erase_slot||!s->write_slot||!s->flush_slot||!seq||!digest||!sig||!hash||!verify||s->slot_capacity<SRR1_SLOT_HEADER_SIZE+4)return -1;
 have=srr1_load_manifest(s,hash,verify,ctx,&active,&old);if(have<0)return -2;if(have&&seq<=old.sequence)return -3;
 signed_message(seq,0,digest,msg);
 /* Signature covers the real payload length, so final verification is deferred. */
 memset(st,0,sizeof(*st));st->storage=s;st->hash=hash;st->verify=verify;st->crypto_ctx=ctx;st->sequence=seq;st->total_length=total_length;memcpy(st->digest,digest,32);memcpy(st->signature,sig,64);st->target_slot=have?(active^1u):0u;
 st->crc_state=0xffffffffu;st->total_length=0;
 if(hash->init(ctx))return -4;
 memset(head,0xff,sizeof(head));wr32(head+OFF_MAGIC,SRR1_SLOT_MAGIC);wr32(head+OFF_SEQUENCE,seq);
 /* Length and CRC are written at finish; payload is streamed after the fixed header. */
 if(s->erase_slot(st->target_slot,s->ctx)||s->write_slot(st->target_slot,0,head,sizeof(head),s->ctx)){st->active=0;return -5;}
 st->active=1;return 0;
}
int srr1_stream_install_write(srr1_stream_install_t *st,uint32_t offset,const uint8_t *data,size_t length) {
 uint8_t temp[SRR1_STORAGE_CHUNK_SIZE+4];size_t total,aligned,old_tail;
 if(!st||!st->active||(!data&&length)||length==0||length>SRR1_STORAGE_CHUNK_SIZE||offset!=st->expected_offset||length>UINT32_MAX-st->expected_offset||length>st->total_length-st->expected_offset)return -1;
 if(st->hash->update(data,length,st->crypto_ctx))return -2;
 st->crc_state=crc_update(st->crc_state,data,length);old_tail=st->tail_length;memcpy(temp,st->tail,old_tail);memcpy(temp+old_tail,data,length);total=old_tail+length;aligned=total&~(size_t)3u;
 if(aligned&&st->storage->write_slot(st->target_slot,SRR1_SLOT_HEADER_SIZE+st->expected_offset-old_tail,temp,aligned,st->storage->ctx))return -3;
 st->tail_length=total-aligned;if(st->tail_length)memcpy(st->tail,temp+aligned,st->tail_length);
 st->expected_offset+=(uint32_t)length;return 0;
}
int srr1_stream_install_finish(srr1_stream_install_t *st) {
 uint8_t digest[32],pad[4],crc[4],marker[4];srr1_manifest_info_t check;uint8_t msg[40];int r;
 if(!st||!st->active||!st->expected_offset||st->expected_offset!=st->total_length)return -1;
 memset(pad,0xff,sizeof(pad));
 if(st->tail_length&&st->storage->write_slot(st->target_slot,SRR1_SLOT_HEADER_SIZE+st->expected_offset-st->tail_length,pad,4,st->storage->ctx))return -2;
 if(st->hash->final(digest,st->crypto_ctx)||memcmp(digest,st->digest,32))return -3;
 signed_message(st->sequence,st->expected_offset,st->digest,msg);if(!st->verify(msg,sizeof(msg),st->signature,st->crypto_ctx))return -4;
 {uint8_t lenbuf[4];wr32(lenbuf,st->expected_offset);if(st->storage->write_slot(st->target_slot,OFF_LENGTH,lenbuf,4,st->storage->ctx))return -5;}
 wr32(crc,st->crc_state^0xffffffffu);if(st->storage->write_slot(st->target_slot,OFF_CRC,crc,4,st->storage->ctx))return -5;
 if(st->storage->write_slot(st->target_slot,OFF_DIGEST,st->digest,32,st->storage->ctx)||
    st->storage->write_slot(st->target_slot,OFF_SIGNATURE,st->signature,64,st->storage->ctx)||
    st->storage->flush_slot(st->target_slot,st->storage->ctx))return -6;
 r=valid(st->storage,st->target_slot,&check,st->hash,st->verify,st->crypto_ctx,1);if(r!=1)return -7;
 wr32(marker,COMMIT_MARKER);if(st->storage->write_slot(st->target_slot,OFF_COMMIT,marker,4,st->storage->ctx)||st->storage->flush_slot(st->target_slot,st->storage->ctx))return -8;
 if(valid(st->storage,st->target_slot,&check,st->hash,st->verify,st->crypto_ctx,0)!=1)return -9;
 st->active=0;return 1;
}
void srr1_stream_install_abort(srr1_stream_install_t *st){if(st){st->active=0;memset(st->tail,0,sizeof(st->tail));}}
