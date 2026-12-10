#include "srr1.h"
#include <string.h>
#define HB ((size_t)sizeof(srr1_slot_header_t))
static uint16_t rd16(const uint8_t*p){return (uint16_t)(((uint16_t)p[0]<<8)|p[1]);}
static void wr16(uint8_t*p,uint16_t v){p[0]=(uint8_t)(v>>8);p[1]=(uint8_t)v;}
int srr1_encode(const srr1_instruction_t*x,uint8_t o[8]){if(!x||!o||x->opcode>63||!x->sensor_id||!x->action_id||x->op>5)return -1;o[0]=x->opcode;wr16(o+1,x->sensor_id);o[3]=x->op;wr16(o+4,(uint16_t)x->threshold);wr16(o+6,x->action_id);return 0;}
int srr1_decode(const uint8_t i[8],srr1_instruction_t*x){if(!i||!x)return -1;x->opcode=i[0];x->sensor_id=rd16(i+1);x->op=i[3];x->threshold=(int16_t)rd16(i+4);x->action_id=rd16(i+6);return (x->opcode<=63&&x->sensor_id&&x->action_id&&x->op<=5)?0:-1;}
int srr1_compare(int32_t v,uint8_t o,int16_t t){switch(o){case 0:return v==t;case 1:return v!=t;case 2:return v<t;case 3:return v<=t;case 4:return v>t;case 5:return v>=t;default:return -1;}}
int srr1_authorized_dispatch(const srr1_instruction_t*x,srr1_authorize_fn f,void*c){if(!x||!f||x->opcode>63||!x->sensor_id||!x->action_id||x->op>5)return -1;return f(x->opcode,x->action_id,c)?1:0;}
uint32_t srr1_crc32(const uint8_t*p,size_t n){uint32_t c=0xffffffffu;size_t i;unsigned k;for(i=0;i<n;i++){c^=p[i];for(k=0;k<8;k++)c=(c>>1)^((c&1u)?0xedb88320u:0u);}return c^0xffffffffu;}
static int valid(const srr1_storage_t*s,unsigned slot,srr1_slot_header_t*h,srr1_hash_fn hash,srr1_verify_fn verify,void*ctx){
 uint8_t buf[256],actual[32],msg[40];size_t off=0;uint32_t crc=0xffffffffu;uint8_t *all;size_t i;unsigned k;
 if(s->read_slot(slot,0,h,HB,s->ctx)||h->magic!=SRR1_SLOT_MAGIC||h->committed!=0xa5||!h->payload_len||h->payload_len>s->slot_capacity-HB)return 0;
 /* Bounded streaming CRC; digest callback is applied to a bounded full manifest buffer by caller size policy. */
 if(h->payload_len>65536u)return 0;
 all=(uint8_t*)0;
 {static uint8_t payload[65536];while(off<h->payload_len){size_t n=h->payload_len-off;if(n>sizeof(buf))n=sizeof(buf);if(s->read_slot(slot,HB+off,buf,n,s->ctx))return 0;memcpy(payload+off,buf,n);for(i=0;i<n;i++){crc^=buf[i];for(k=0;k<8;k++)crc=(crc>>1)^((crc&1u)?0xedb88320u:0u);}off+=n;}if((crc^0xffffffffu)!=h->crc32)return 0;if(hash(payload,h->payload_len,actual,ctx)||memcmp(actual,h->digest,32))return 0;}
 msg[0]=h->sequence>>24;msg[1]=h->sequence>>16;msg[2]=h->sequence>>8;msg[3]=h->sequence;msg[4]=h->payload_len>>24;msg[5]=h->payload_len>>16;msg[6]=h->payload_len>>8;msg[7]=h->payload_len;memcpy(msg+8,h->digest,32);(void)all;return verify(msg,40,h->signature,ctx)!=0;
}
int srr1_load_manifest(const srr1_storage_t*s,srr1_hash_fn hash,srr1_verify_fn verify,void*c,unsigned*a,srr1_slot_header_t*out){srr1_slot_header_t x,y;int vx,vy;unsigned n;if(!s||!hash||!verify||!a||!out)return -1;vx=valid(s,0,&x,hash,verify,c);vy=valid(s,1,&y,hash,verify,c);if(!vx&&!vy)return 0;n=(!vy||(vx&&x.sequence>=y.sequence))?0:1;*a=n;*out=n?y:x;return 1;}
int srr1_install_manifest(const srr1_storage_t*s,uint32_t seq,const uint8_t*p,size_t n,const uint8_t d[32],const uint8_t sig[64],srr1_hash_fn hash,srr1_verify_fn verify,void*c,unsigned*a){
 srr1_slot_header_t old,h,check;unsigned active=0,target;int have;uint8_t actual[32],msg[40],commit=0xa5;
 if(!s||!s->read_slot||!s->erase_slot||!s->write_slot||!s->flush_slot||!p||!n||n>65536u||!d||!sig||!hash||!verify||!a||n>s->slot_capacity-HB)return -1;
 if(hash(p,n,actual,c)||memcmp(actual,d,32))return -2;
 have=srr1_load_manifest(s,hash,verify,c,&active,&old);
 if(have<0)return -3;
 if(have&&seq<=old.sequence)return -4;
 target=have?(active^1u):0u;
 msg[0]=seq>>24;msg[1]=seq>>16;msg[2]=seq>>8;msg[3]=seq;msg[4]=n>>24;msg[5]=n>>16;msg[6]=n>>8;msg[7]=n;memcpy(msg+8,d,32);if(!verify(msg,40,sig,c))return -5;
 memset(&h,0,sizeof(h));h.magic=SRR1_SLOT_MAGIC;h.sequence=seq;h.payload_len=(uint32_t)n;memcpy(h.digest,d,32);memcpy(h.signature,sig,64);h.crc32=srr1_crc32(p,n);
 if(s->erase_slot(target,s->ctx)||s->write_slot(target,0,&h,HB,s->ctx)||s->write_slot(target,HB,p,n,s->ctx)||s->flush_slot(target,s->ctx))return -6;
 if(s->read_slot(target,0,&check,HB,s->ctx)||check.sequence!=seq||check.crc32!=h.crc32)return -7;
 if(s->write_slot(target,offsetof(srr1_slot_header_t,committed),&commit,1,s->ctx)||s->flush_slot(target,s->ctx)||!valid(s,target,&check,hash,verify,c))return -8;
 *a=target;
 return 1;
}
