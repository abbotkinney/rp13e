#include "../srr1/srr1_udp_transport.h"
#include <assert.h>
#include <string.h>
#include <stdio.h>
#include <unistd.h>
#include <arpa/inet.h>
int main(void){int a=socket(AF_INET,SOCK_DGRAM,0),b=socket(AF_INET,SOCK_DGRAM,0);struct sockaddr_in aa,bb,pa,pb;srr1_udp_link_t la,lb;srr1_transport_t ta,tb;uint8_t payload[4]={9,8,7,6},frame[SRR1_TRANSPORT_MAX_FRAME];size_t n=0;uint32_t off;const uint8_t*out;size_t len;
 assert(a>=0&&b>=0);memset(&aa,0,sizeof(aa));memset(&bb,0,sizeof(bb));aa.sin_family=bb.sin_family=AF_INET;aa.sin_addr.s_addr=bb.sin_addr.s_addr=htonl(INADDR_LOOPBACK);aa.sin_port=bb.sin_port=0;
 assert(bind(a,(struct sockaddr*)&aa,sizeof(aa))==0&&bind(b,(struct sockaddr*)&bb,sizeof(bb))==0);socklen_t z=sizeof(aa);assert(getsockname(a,(struct sockaddr*)&aa,&z)==0);z=sizeof(bb);assert(getsockname(b,(struct sockaddr*)&bb,&z)==0);pa=bb;pb=aa;
 assert(srr1_udp_transport_init(&la,a,(struct sockaddr*)&pa,sizeof(pa),&ta)==0);assert(srr1_udp_transport_init(&lb,b,(struct sockaddr*)&pb,sizeof(pb),&tb)==0);
 assert(srr1_transport_send_chunk(&ta,123,payload,sizeof(payload))==0);assert(tb.receive(tb.ctx,frame,sizeof(frame),&n,1000)==0);
 assert(srr1_transport_parse_chunk(frame,n,&off,&out,&len)==0&&off==123&&len==4&&!memcmp(out,payload,4));close(a);close(b);puts("SRR1 UDP loopback transport PASS");return 0;}
