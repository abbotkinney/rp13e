#include "srr1_transport.h"
#include "srr1_node.h"
#define CHUNK_HEADER 7u
#define FRAME_HELLO 1u
#define FRAME_CHUNK 2u
static void put32(uint8_t*p,uint32_t v){p[0]=(uint8_t)(v>>24);p[1]=(uint8_t)(v>>16);p[2]=(uint8_t)(v>>8);p[3]=(uint8_t)v;}
static uint32_t get32(const uint8_t*p){return((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
int srr1_transport_send_hello(const srr1_transport_t*t,const srr1_node_t*n){uint8_t f[1+SRR1_NODE_HELLO_SIZE];if(!t||!t->send||!n)return -1;f[0]=FRAME_HELLO;if(srr1_node_make_hello(n,f+1))return -2;return t->send(t->ctx,f,sizeof(f));}
int srr1_transport_send_chunk(const srr1_transport_t*t,uint32_t off,const uint8_t*d,size_t n){uint8_t f[SRR1_TRANSPORT_MAX_FRAME];size_t i;if(!t||!t->send||(!d&&n)||n>SRR1_TRANSPORT_MAX_FRAME-CHUNK_HEADER)return -1;f[0]=FRAME_CHUNK;put32(f+1,off);f[5]=(uint8_t)(n>>8);f[6]=(uint8_t)n;for(i=0;i<n;i++)f[CHUNK_HEADER+i]=d[i];return t->send(t->ctx,f,CHUNK_HEADER+n);}
int srr1_transport_parse_chunk(const uint8_t*f,size_t n,uint32_t*off,const uint8_t**d,size_t*len){size_t z;if(!f||!off||!d||!len||n<CHUNK_HEADER||f[0]!=FRAME_CHUNK)return -1;z=((size_t)f[5]<<8)|f[6];if(z!=n-CHUNK_HEADER)return -2;*off=get32(f+1);*d=f+CHUNK_HEADER;*len=z;return 0;}
static int emit_transport(uint32_t off,const uint8_t*d,size_t n,void*ctx){return srr1_transport_send_chunk((const srr1_transport_t*)ctx,off,d,n);}
int srr1_transport_send_node_manifest(const srr1_transport_t*t,const srr1_node_t*n){if(!t||!n)return -1;return srr1_node_export(n,emit_transport,(void*)t);}
