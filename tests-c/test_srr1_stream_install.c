#include "../srr1/srr1_stream.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define CAP 2048u
typedef struct {uint8_t slot[2][CAP];uint32_t h[8];uint8_t frames[4][SRR1_TRANSPORT_MAX_FRAME];size_t frame_len[4],frame_count,next;} fixture_t;
static int rd(unsigned s,size_t o,void*p,size_t n,void*c){fixture_t*f=c;if(s>1||o+n>CAP)return -1;memcpy(p,f->slot[s]+o,n);return 0;}
static int er(unsigned s,void*c){fixture_t*f=c;if(s>1)return -1;memset(f->slot[s],0xff,CAP);return 0;}
static int wr(unsigned s,size_t o,const void*p,size_t n,void*c){fixture_t*f=c;if(s>1||o+n>CAP||(o&3u)||(n&3u))return -1;memcpy(f->slot[s]+o,p,n);return 0;}
static int fl(unsigned s,void*c){(void)c;return s>1?-1:0;}
static int hi(void*c){fixture_t*f=c;unsigned i;for(i=0;i<8;i++)f->h[i]=2166136261u^(i*0x9e3779b9u);return 0;}
static int hu(const uint8_t*p,size_t n,void*c){fixture_t*f=c;size_t i;unsigned j;for(i=0;i<n;i++)for(j=0;j<8;j++)f->h[j]=(f->h[j]^((uint32_t)p[i]+j))*16777619u;return 0;}
static int hf(uint8_t out[32],void*c){fixture_t*f=c;unsigned i;for(i=0;i<8;i++){out[4*i]=(uint8_t)(f->h[i]>>24);out[4*i+1]=(uint8_t)(f->h[i]>>16);out[4*i+2]=(uint8_t)(f->h[i]>>8);out[4*i+3]=(uint8_t)f->h[i];}return 0;}
static int verify(const uint8_t*m,size_t n,const uint8_t sig[64],void*c){(void)m;(void)c;return n==40&&sig[0]==0x5a;}
static int capture(void*c,const uint8_t*f,size_t n){fixture_t*x=c;if(x->frame_count>=4||n>SRR1_TRANSPORT_MAX_FRAME)return -1;memcpy(x->frames[x->frame_count],f,n);x->frame_len[x->frame_count++]=n;return 0;}
static int receive(void*c,uint8_t*f,size_t cap,size_t*n,uint32_t timeout){fixture_t*x=c;(void)timeout;if(x->next>=x->frame_count||x->frame_len[x->next]>cap)return -1;*n=x->frame_len[x->next];memcpy(f,x->frames[x->next],*n);x->next++;return 0;}
int main(void){
 fixture_t f;srr1_storage_t storage={rd,er,wr,fl,&f,CAP};srr1_hash_provider_t hp={hi,hu,hf};srr1_flash_stream_sink_t flash_sink;srr1_stream_sink_t sink;srr1_transport_t tx={capture,receive,&f},rx={NULL,receive,&f};
 uint8_t payload[701],digest[32],sig[64]={0x5a};unsigned active=99;srr1_manifest_info_t info;size_t i,off;
 memset(&f,0,sizeof(f));memset(f.slot,0xff,sizeof(f.slot));for(i=0;i<sizeof(payload);i++)payload[i]=(uint8_t)(i*13u);
 assert(hi(&f)==0&&hu(payload,sizeof(payload),&f)==0&&hf(digest,&f)==0);
 for(off=0;off<sizeof(payload);){size_t n=sizeof(payload)-off;if(n>256)n=256;assert(srr1_transport_send_chunk(&tx,(uint32_t)off,payload+off,n)==0);off+=n;}
 assert(f.frame_count==3);assert(srr1_flash_stream_sink_init(&flash_sink,&storage,&hp,verify,&f,&sink)==0);
 assert(srr1_transport_receive_bundle(&rx,&sink,1,sizeof(payload),digest,sig,100)==1);
 assert(srr1_load_manifest(&storage,&hp,verify,&f,&active,&info)==1&&active==0&&info.sequence==1&&info.payload_len==sizeof(payload));
 assert(!memcmp(f.slot[0]+SRR1_SLOT_HEADER_SIZE,payload,sizeof(payload)));
 puts("SRR1 end-to-end transport-to-flash streaming install PASS");return 0;
}
