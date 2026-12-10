#include "../srr1/srr1_stream.h"
#include <assert.h>
#include <string.h>
#include <stdio.h>
typedef struct{uint8_t frames[3][SRR1_TRANSPORT_MAX_FRAME];size_t lengths[3],next;uint8_t data[500];size_t received;int committed,aborted;} fixture_t;
static int receive(void*c,uint8_t*f,size_t cap,size_t*n,uint32_t timeout){fixture_t*x=c;(void)timeout;if(x->next>=3||x->lengths[x->next]>cap)return -1;*n=x->lengths[x->next];memcpy(f,x->frames[x->next],*n);x->next++;return 0;}
static int begin(void*c,uint32_t seq,uint32_t total,const uint8_t*d,const uint8_t*s){(void)c;(void)d;(void)s;return seq==9&&total==500?0:-1;}
static int write_chunk(void*c,uint32_t off,const uint8_t*d,size_t n){fixture_t*x=c;if(off!=x->received||n>sizeof(x->data)-off)return -1;memcpy(x->data+off,d,n);x->received+=n;return 0;}
static int finish(void*c){fixture_t*x=c;x->committed=(x->received==500);return x->committed?0:-1;}
static void abort_sink(void*c){((fixture_t*)c)->aborted++;}
static int send_capture(void*c,const uint8_t*f,size_t n){fixture_t*x=c;size_t i=x->next++;if(i>=3)return -1;memcpy(x->frames[i],f,n);x->lengths[i]=n;return 0;}
int main(void){fixture_t f={0};srr1_transport_t tx={send_capture,receive,&f},rx={0,receive,&f};srr1_stream_sink_t sink={begin,write_chunk,finish,abort_sink,&f};uint8_t a[256],b[244],d[32]={0},sig[64]={0};size_t i;
 for(i=0;i<sizeof(a);i++){a[i]=(uint8_t)i;}
 for(i=0;i<sizeof(b);i++){b[i]=(uint8_t)(i+7);}
 assert(srr1_transport_send_chunk(&tx,0,a,sizeof(a))==0);assert(srr1_transport_send_chunk(&tx,256,b,sizeof(b))==0);
 /* Reset loopback cursor before receiving the queued frames. */
 f.next=0;
 assert(srr1_transport_receive_bundle(&rx,&sink,9,500,d,sig,10)==1);
 assert(f.committed&&f.received==500&&!f.aborted&&f.data[256]==7);
 puts("SRR1 bounded transport streaming receive PASS");return 0;}
