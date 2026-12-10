#include "srr1_udp_transport.h"
#include <string.h>
#include <sys/select.h>
#ifndef ESP_PLATFORM
#include <netinet/in.h>
#include <sys/types.h>
#endif
static int same_peer(const struct sockaddr_storage*a,const struct sockaddr*b,socklen_t n){
 if(!a||!b||a->ss_family!=b->sa_family)return 0;
 if(b->sa_family==AF_INET){const struct sockaddr_in*x=(const struct sockaddr_in*)a,*y=(const struct sockaddr_in*)b;(void)n;return x->sin_port==y->sin_port&&x->sin_addr.s_addr==y->sin_addr.s_addr;}
 if(b->sa_family==AF_INET6){const struct sockaddr_in6*x=(const struct sockaddr_in6*)a,*y=(const struct sockaddr_in6*)b;(void)n;return x->sin6_port==y->sin6_port&&memcmp(&x->sin6_addr,&y->sin6_addr,sizeof(x->sin6_addr))==0;}
 return 0;
}
static int udp_send(void*ctx,const uint8_t*f,size_t n){srr1_udp_link_t*l=ctx;int r;if(!l||l->socket_fd<0||!f||!n||n>SRR1_TRANSPORT_MAX_FRAME)return -1;r=(int)sendto(l->socket_fd,(const char*)f,n,0,(const struct sockaddr*)&l->peer,l->peer_length);return r==(int)n?0:-1;}
static int udp_receive(void*ctx,uint8_t*f,size_t cap,size_t*n,uint32_t timeout){srr1_udp_link_t*l=ctx;fd_set set;struct timeval tv;struct sockaddr_storage from;uint8_t probe[SRR1_TRANSPORT_MAX_FRAME+1u];socklen_t flen=sizeof(from);int ready;ssize_t got;
 if(!l||l->socket_fd<0||!f||!n) return -1;
 FD_ZERO(&set);FD_SET(l->socket_fd,&set);tv.tv_sec=(long)(timeout/1000u);tv.tv_usec=(long)((timeout%1000u)*1000u);
 ready=select(l->socket_fd+1,&set,NULL,NULL,&tv);if(ready<=0)return -1;
 got=recvfrom(l->socket_fd,(char*)probe,sizeof(probe),0,(struct sockaddr*)&from,&flen);if(got<=0||(size_t)got>cap||(size_t)got>sizeof(probe))return -1;
 if(!same_peer(&l->peer,(const struct sockaddr*)&from,flen)) return -2;
 memcpy(f,probe,(size_t)got);
 *n=(size_t)got;
 return 0;
}
int srr1_udp_transport_init(srr1_udp_link_t*l,int fd,const struct sockaddr*peer,socklen_t len,srr1_transport_t*out){
 if(!l||fd<0||!peer||!out||len>sizeof(l->peer)||len<sizeof(sa_family_t))return -1;
 memset(l,0,sizeof(*l));memcpy(&l->peer,peer,len);l->peer_length=len;l->socket_fd=fd;
 out->send=udp_send;out->receive=udp_receive;out->ctx=l;return 0;
}
