#ifndef RP13E_SRR1_UDP_TRANSPORT_H
#define RP13E_SRR1_UDP_TRANSPORT_H
#include "srr1_transport.h"
#ifdef ESP_PLATFORM
#include "lwip/sockets.h"
#else
#include <sys/socket.h>
#endif
typedef struct { int socket_fd; struct sockaddr_storage peer; socklen_t peer_length; } srr1_udp_link_t;
/* IPv4/IPv6 UDP datagram adapter. The socket is caller-created/bound; the
 * configured peer address is enforced on receive. UDP is not encrypted or
 * cryptographically authenticated by this adapter. */
int srr1_udp_transport_init(srr1_udp_link_t *,int,const struct sockaddr *,socklen_t,srr1_transport_t *);
#endif
