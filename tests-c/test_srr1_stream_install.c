#include "../srr1/srr1.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define CAP 2048u
typedef struct {uint8_t slot[2][CAP];uint32_t h[8];} fixture_t;
static int rd(unsigned s,size_t o,void*p,size_t n,void*c){fixture_t*f=c;if(s>1||o+n>CAP)return -1;memcpy(p,f->slot[s]+o,n);return 0;}
static int er(unsigned s,void*c){fixture_t*f=c;if(s>1)return -1;memset(f->slot[s],0xff,CAP);return 0;}
static int wr(unsigned s,size_t o,const void*p,size_t n,void*c){fixture_t*f=c;if(s>1||o+n>CAP||(o&3u)||(n&3u))return -1;memcpy(f->slot[s]+o,p,n);return 0;}
static int fl(unsigned s,void*c){(void)c;return s>1?-1:0;}
static int hi(void*c){fixture_t*f=c;unsigned i;for(i=0;i<8;i++)f->h[i]=2166136261u^(i*0x9e3779b9u);return 0;}
static int hu(const uint8_t*p,size_t n,void*c){fixture_t*f=c;size_t i;unsigned j;for(i=0;i<n;i++)for(j=0;j<8;j++)f->h[j]=(f->h[j]^((uint32_t)p[i]+j))*16777619u;return 0;}
static int hf(uint8_t out[32],void*c){fixture_t*f=c;unsigned i;for(i=0;i<8;i++){out[4*i]=(uint8_t)(f->h[i]>>24);out[4*i+1]=(uint8_t)(f->h[i]>>16);out[4*i+2]=(uint8_t)(f->h[i]>>8);out[4*i+3]=(uint8_t)f->h[i];}return 0;}
static int verify(const uint8_t*m,size_t n,const uint8_t sig[64],void*c){(void)m;(void)c;return n==40&&sig[0]==0x5a;}
int main(void){fixture_t f;srr1_storage_t s={rd,er,wr,fl,&f,CAP};srr1_hash_provider_t hp={hi,hu,hf};srr1_stream_install_t st;uint8_t payload[701],digest[32],sig[64]={0x5a};unsigned active=99; srr1_manifest_info_t info;size_t i,off=0;
 memset(&f,0,sizeof(f));memset(f.slot,0xff,sizeof(f.slot));for(i=0;i<sizeof(payload);i++)payload[i]=(uint8_t)(i*13u);
 assert(hi(&f)==0);assert(hu(payload,sizeof(payload),&f)==0);assert(hf(digest,&f)==0);
 assert(srr1_stream_install_begin(&st,&s,1,sizeof(payload),digest,sig,&hp,verify,&f)==0);
 while(off<sizeof(payload)){size_t n=sizeof(payload)-off;if(n>173)n=173;assert(srr1_stream_install_write(&st,(uint32_t)off,payload+off,n)==0);off+=n;}
 assert(srr1_stream_install_finish(&st)==1);
 assert(srr1_load_manifest(&s,&hp,verify,&f,&active,&info)==1&&active==0&&info.sequence==1&&info.payload_len==sizeof(payload));
 assert(!memcmp(f.slot[0]+SRR1_SLOT_HEADER_SIZE,payload,sizeof(payload)));
 puts("SRR1 bounded flash streaming install PASS");return 0;}
