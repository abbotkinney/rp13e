#include "srr1_transport.h"
#define CHUNK_HEADER 6u
static void put32(uint8_t*p,uint32_t v){p[0]=(uint8_t)(v>>24);p[1]=(uint8_t)(v>>16);p[2]=(uint8_t)(v>>8);p[3]=(uint8_t)v;}
static uint32_t get32(const uint8_t*p){return((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
int srr1_transport_send_chunk(const srr1_transport_t*t,uint32_t off,const uint8_t*d,size_t n){uint8_t f[SRR1_TRANSPORT_MAX_FRAME];if(!t||!t->send||(!d&&n)||n>SRR1_TRANSPORT_MAX_FRAME-CHUNK_HEADER)return -1;put32(f,off);f[4]=(uint8_t)(n>>8);f[5]=(uint8_t)n;{size_t i;for(i=0;i<n;i++)f[CHUNK_HEADER+i]=d[i];}return t->send(t->ctx,f,CHUNK_HEADER+n);}
int srr1_transport_parse_chunk(const uint8_t*f,size_t n,uint32_t*off,const uint8_t**d,size_t*len){size_t z;if(!f||!off||!d||!len||n<CHUNK_HEADER)return -1;z=((size_t)f[4]<<8)|f[5];if(z!=n-CHUNK_HEADER)return -2;*off=get32(f);*d=f+CHUNK_HEADER;*len=z;return 0;}
