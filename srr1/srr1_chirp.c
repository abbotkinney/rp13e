#include "srr1_chirp.h"
#include <string.h>

static int session_matches(const srr1_chirp_t *c) {
 const srr1_peer_session_t *s;
 if(!c || !(s=c->session) || s->state!=2 || s->peer_id!=c->peer_id ||
    s->transcript_n!=c->transcript_n ||
    s->transcript_n>SRR1_CHIRP_TRANSCRIPT_MAX) return 0;
 return memcmp(s->transcript,c->transcript,c->transcript_n)==0;
}
int srr1_chirp_init(srr1_chirp_t *c,const srr1_peer_session_t *s,
 srr1_chirp_verify_fn verify,srr1_chirp_policy_fn policy,void *ctx) {
 if(!c || !s || s->state!=2 || !s->peer_id || !s->transcript_n ||
    s->transcript_n>SRR1_CHIRP_TRANSCRIPT_MAX || !s->crypto ||
    !s->crypto->random || !verify || !policy) return SRR1_CHIRP_ERR_ARG;
 memset(c,0,sizeof(*c));c->session=s;c->peer_id=s->peer_id;
 c->transcript_n=s->transcript_n;memcpy(c->transcript,s->transcript,s->transcript_n);
 c->verify=verify;c->policy=policy;c->ctx=ctx;return SRR1_CHIRP_OK;
}
int srr1_chirp_begin_test(srr1_chirp_t *c,uint32_t cap,uint16_t test,
 uint64_t now,uint64_t window,srr1_chirp_test_t *out) {
 if(!c || !out || !cap || !test || !window) return SRR1_CHIRP_ERR_ARG;
 if(!session_matches(c)) return SRR1_CHIRP_ERR_STATE;
 if(window>UINT64_MAX-now) return SRR1_CHIRP_ERR_ARG;
 c->pending=0;memset(&c->test,0,sizeof(c->test));c->test.capability_id=cap;
 c->test.test_id=test;c->test.deadline_ms=now+window;
 if(c->session->crypto->random(c->test.challenge,sizeof(c->test.challenge),
    c->session->crypto->ctx)!=0) { memset(&c->test,0,sizeof(c->test)); return SRR1_CHIRP_ERR_STATE; }
 c->pending=1;*out=c->test;return SRR1_CHIRP_OK;
}
int srr1_chirp_complete_test(srr1_chirp_t *c,const uint8_t *proof,
 size_t proof_n,uint64_t now,srr1_chirp_lease_t *out) {
 uint64_t duration=0;size_t i,slot=SRR1_CHIRP_MAX_LEASES;
 srr1_chirp_lease_t lease;
 if(!c || !out || (!proof && proof_n) || !proof_n) return SRR1_CHIRP_ERR_ARG;
 if(!session_matches(c) || !c->pending) return SRR1_CHIRP_ERR_STATE;
 if(now>=c->test.deadline_ms) {c->pending=0;return SRR1_CHIRP_ERR_EXPIRED;}
 if(c->verify(c->peer_id,c->test.capability_id,c->test.test_id,
    c->test.challenge,proof,proof_n,c->ctx)!=0) {
  c->pending=0;return SRR1_CHIRP_ERR_AUTH;
 }
 if(c->policy(c->peer_id,c->test.capability_id,c->test.test_id,now,
    &duration,c->ctx)!=0 || !duration || duration>UINT64_MAX-now) {
  c->pending=0;return SRR1_CHIRP_ERR_POLICY;
 }
 for(i=0;i<c->lease_count;i++) {
  if(c->leases[i].capability_id==c->test.capability_id) {slot=i;break;}
 }
 if(slot==SRR1_CHIRP_MAX_LEASES) {
  if(c->lease_count>=SRR1_CHIRP_MAX_LEASES) {c->pending=0;return SRR1_CHIRP_ERR_FULL;}
  slot=c->lease_count++;
 }
 memset(&lease,0,sizeof(lease));lease.peer_id=c->peer_id;
 lease.capability_id=c->test.capability_id;lease.test_id=c->test.test_id;
 lease.issued_at_ms=now;lease.expires_at_ms=now+duration;
 memcpy(lease.challenge,c->test.challenge,sizeof(lease.challenge));
 c->leases[slot]=lease;*out=lease;c->pending=0;
 memset(&c->test,0,sizeof(c->test));return SRR1_CHIRP_OK;
}
int srr1_chirp_check(const srr1_chirp_t *c,uint32_t cap,uint64_t now) {
 size_t i;if(!c || !cap)return SRR1_CHIRP_ERR_ARG;
 if(!session_matches(c))return SRR1_CHIRP_ERR_STATE;
 for(i=0;i<c->lease_count;i++) if(c->leases[i].capability_id==cap) {
  if(now>=c->leases[i].expires_at_ms)return SRR1_CHIRP_ERR_EXPIRED;
  return SRR1_CHIRP_OK;
 }
 return SRR1_CHIRP_ERR_NOT_FOUND;
}
int srr1_chirp_revoke(srr1_chirp_t *c,uint32_t cap) {
 size_t i;if(!c || !cap)return SRR1_CHIRP_ERR_ARG;
 for(i=0;i<c->lease_count;i++)if(c->leases[i].capability_id==cap) {
  size_t j;for(j=i+1;j<c->lease_count;j++)c->leases[j-1]=c->leases[j];
  memset(&c->leases[--c->lease_count],0,sizeof(c->leases[0]));
  return SRR1_CHIRP_OK;
 }
 return SRR1_CHIRP_ERR_NOT_FOUND;
}
void srr1_chirp_expire(srr1_chirp_t *c,uint64_t now) {
 size_t i=0;if(!c)return;
 while(i<c->lease_count) {
  if(now>=c->leases[i].expires_at_ms) {
   size_t j;for(j=i+1;j<c->lease_count;j++)c->leases[j-1]=c->leases[j];
   memset(&c->leases[--c->lease_count],0,sizeof(c->leases[0]));
  } else i++;
 }
 if(c->pending && now>=c->test.deadline_ms) {
  c->pending=0;memset(&c->test,0,sizeof(c->test));
 }
}
void srr1_chirp_clear(srr1_chirp_t *c) {
 if(c) {volatile uint8_t *p=(volatile uint8_t *)c;size_t i;
  for(i=0;i<sizeof(*c);i++)p[i]=0;}
}
