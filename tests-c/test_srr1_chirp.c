#include "srr1_chirp.h"
#include <assert.h>
#include <string.h>
static int verify(uint32_t peer,uint32_t cap,uint16_t test,const uint8_t ch[16],
 const uint8_t *proof,size_t n,void *ctx) {
 (void)ch;(void)ctx;return peer==2 && cap==7 && test==3 && n==4 &&
  memcmp(proof,"PASS",4)==0 ? 0 : -1;
}
static int policy(uint32_t peer,uint32_t cap,uint16_t test,uint64_t now,
 uint64_t *duration,void *ctx) {
 (void)now;(void)ctx;if(peer!=2 || cap!=7 || test!=3)return -1;
 *duration=1000;return 0;
}
static int rnd(uint8_t *out,size_t n,void *ctx) {
 size_t i;(void)ctx;for(i=0;i<n;i++)out[i]=(uint8_t)(i+1);return 0;
}
int main(void) {
 srr1_peer_session_t session; srr1_peer_crypto_t crypto;
 srr1_chirp_t chirp; srr1_chirp_test_t test; srr1_chirp_lease_t lease;
 memset(&session,0,sizeof(session));memset(&crypto,0,sizeof(crypto));
 session.state=2;session.peer_id=2;session.transcript_n=2;
 session.transcript[0]=0x41;session.transcript[1]=0x42;
 crypto.random=rnd;session.crypto=&crypto;
 assert(srr1_chirp_init(&chirp,&session,verify,policy,0)==SRR1_CHIRP_OK);
 assert(srr1_chirp_begin_test(&chirp,7,3,100,500,&test)==SRR1_CHIRP_OK);
 assert(test.capability_id==7 && test.test_id==3 && test.deadline_ms==600);
 assert(srr1_chirp_complete_test(&chirp,(const uint8_t *)"NOPE",4,200,&lease)==SRR1_CHIRP_ERR_AUTH);
 assert(srr1_chirp_check(&chirp,7,200)==SRR1_CHIRP_ERR_NOT_FOUND);
 assert(srr1_chirp_begin_test(&chirp,7,3,200,500,&test)==SRR1_CHIRP_OK);
 assert(srr1_chirp_complete_test(&chirp,(const uint8_t *)"PASS",4,300,&lease)==SRR1_CHIRP_OK);
 assert(lease.peer_id==2 && lease.expires_at_ms==1300);
 assert(srr1_chirp_check(&chirp,7,1299)==SRR1_CHIRP_OK);
 assert(srr1_chirp_check(&chirp,7,1300)==SRR1_CHIRP_ERR_EXPIRED);
 srr1_chirp_expire(&chirp,1300);
 assert(srr1_chirp_check(&chirp,7,1300)==SRR1_CHIRP_ERR_NOT_FOUND);
 assert(srr1_chirp_begin_test(&chirp,7,3,1400,100,&test)==SRR1_CHIRP_OK);
 assert(srr1_chirp_complete_test(&chirp,(const uint8_t *)"PASS",4,1501,&lease)==SRR1_CHIRP_ERR_EXPIRED);
 session.transcript[0]^=1;
 assert(srr1_chirp_check(&chirp,7,1200)==SRR1_CHIRP_ERR_STATE);
 srr1_chirp_clear(&chirp);return 0;
}
