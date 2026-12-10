#include "../srr1/srr1_node.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define CAP 512u
typedef struct{uint8_t slot[2][CAP];uint32_t h[8];}fx;
static int rd(unsigned s,size_t o,void*p,size_t n,void*c){fx*f=c;if(s>1||o+n>CAP)return -1;memcpy(p,f->slot[s]+o,n);return 0;}
static int er(unsigned s,void*c){fx*f=c;if(s>1)return -1;memset(f->slot[s],0xff,CAP);return 0;}
static int wr(unsigned s,size_t o,const void*p,size_t n,void*c){fx*f=c;if(s>1||o+n>CAP||(o&3u)||(n&3u))return -1;memcpy(f->slot[s]+o,p,n);return 0;}
static int fl(unsigned s,void*c){(void)c;return s>1?-1:0;}
static int hi(void*c){fx*f=c;unsigned i;for(i=0;i<8;i++)f->h[i]=2166136261u^(i*0x9e3779b9u);return 0;}
static int hu(const uint8_t*p,size_t n,void*c){fx*f=c;size_t i;unsigned j;for(i=0;i<n;i++)for(j=0;j<8;j++)f->h[j]=(f->h[j]^((uint32_t)p[i]+j))*16777619u;return 0;}
static int hf(uint8_t o[32],void*c){fx*f=c;unsigned i;for(i=0;i<8;i++){o[4*i]=(uint8_t)(f->h[i]>>24);o[4*i+1]=(uint8_t)(f->h[i]>>16);o[4*i+2]=(uint8_t)(f->h[i]>>8);o[4*i+3]=(uint8_t)f->h[i];}return 0;}
static int verify(const uint8_t*m,size_t n,const uint8_t sig[64],void*c){(void)m;(void)c;return n==40&&sig[0]==0x5a;}
int main(void){fx f;srr1_storage_t s={rd,er,wr,fl,&f,CAP};srr1_hash_provider_t hp={hi,hu,hf};uint8_t bundle[52]={0},digest[32],sig[64]={0x5a};unsigned slot;srr1_node_t node;srr1_semantic_registry_t registry;
 bundle[0]='S';bundle[1]='R';bundle[2]='B';bundle[3]='1';bundle[4]=1;bundle[6]=0;bundle[7]=3;bundle[11]=52;
 bundle[17]=1;bundle[18]=SRR1_KIND_SENSOR;
 bundle[29]=2;bundle[30]=SRR1_KIND_TRANSITION;bundle[33]=10;bundle[35]=20;
 bundle[41]=3;bundle[42]=SRR1_KIND_HANDLER;bundle[45]=30;bundle[47]=40;bundle[49]=50;
 memset(&f,0,sizeof(f));memset(f.slot,0xff,sizeof(f.slot));assert(hi(&f)==0&&hu(bundle,sizeof(bundle),&f)==0&&hf(digest,&f)==0);
 assert(srr1_install_manifest(&s,1,bundle,sizeof(bundle),digest,sig,&hp,verify,&f,&slot)==1);
 assert(srr1_node_boot(&node,&s,&hp,verify,&f)==1);
 assert(srr1_node_load_semantics(&node,&registry)==1&&registry.definition_count==3);
 assert(srr1_semantic_transition(&registry,10,20)->definition_id==2);
 assert(srr1_semantic_handler(&registry,30,40)->definition_id==3);
 puts("SRR1 authenticated node boot-to-semantic-index integration PASS");return 0;}
