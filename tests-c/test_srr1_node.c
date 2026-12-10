#include "../srr1/srr1_node.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
int main(void) {
 srr1_node_t n;srr1_node_hello_t p,q;uint8_t w[SRR1_NODE_HELLO_SIZE];memset(&n,0,sizeof(n));memset(&p,0,sizeof(p));
 p.protocol_major=SRR1_NODE_PROTOCOL_MAJOR;p.sequence=7;p.payload_len=128;memset(p.digest,0x42,32);
 assert(srr1_node_compare_peer(&n,&p)==SRR1_PEER_REQUEST_MANIFEST);p.sequence=0;p.payload_len=0;memset(p.digest,0,32);assert(srr1_node_compare_peer(&n,&p)==SRR1_PEER_SHARED_DICTIONARY);p.sequence=7;p.payload_len=128;memset(p.digest,0x42,32);assert(srr1_node_make_hello(&n,w)==0);assert(srr1_node_parse_hello(w,&q)==0&&q.sequence==0);
 w[4]=2;assert(srr1_node_parse_hello(w,&q)==-1);w[4]=SRR1_NODE_PROTOCOL_MAJOR;
 n.has_manifest=1;n.manifest.sequence=7;n.manifest.payload_len=128;memset(n.manifest.digest,0x42,32);
 assert(srr1_node_compare_peer(&n,&p)==SRR1_PEER_SHARED_DICTIONARY);p.digest[0]^=1;assert(srr1_node_compare_peer(&n,&p)==SRR1_PEER_CONFLICT);
 p.digest[0]^=1;p.sequence=8;assert(srr1_node_compare_peer(&n,&p)==SRR1_PEER_REQUEST_MANIFEST);p.sequence=6;assert(srr1_node_compare_peer(&n,&p)==SRR1_PEER_LOCAL_AHEAD);
 puts("SRR1 node hello + two-node negotiation tests PASS");return 0;
}
