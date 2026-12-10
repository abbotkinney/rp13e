#include "srr1_rlink_sx1262.h"
#include <string.h>
#define RADIO_TIMEOUT_DEFAULT 30000u
static rlink_status_t caps(void *ctx,rlink_transport_caps_t *o) {
 srr1_rlink_sx1262_t *a=(srr1_rlink_sx1262_t *)ctx;
 if(!a||!o||!a->radio||!a->session)return RLINK_ERR_INVALID;
 memset(o,0,sizeof(*o));o->abi_version=RLINK_TRANSPORT_ABI_V1;
 o->struct_size=(uint16_t)sizeof(*o);o->kind=RLINK_TRANSPORT_DIRECT_SX126X;
 o->capabilities=RLINK_CAP_OWNS_CHANNEL_ACCESS|RLINK_CAP_RSSI_SNR;
 o->max_payload_bytes=SRR1_SX1262_MAX_PACKET-SRR1_PEER_WIRE_OVERHEAD;
 o->nominal_rate_bps=a->nominal_rate_bps;o->interface_id=a->interface_id;
 o->channel_access_authority_id=a->channel_authority_id;return RLINK_OK;
}
static rlink_status_t send_packet(void *ctx,const uint8_t *p,size_t n) {
 srr1_rlink_sx1262_t *a=(srr1_rlink_sx1262_t *)ctx;
 uint8_t frame[SRR1_SX1262_MAX_PACKET];size_t frame_n=0;
 if(!a||!a->radio||!a->session||!p||!n)return RLINK_ERR_INVALID;
 if(n>sizeof(frame)-SRR1_PEER_WIRE_OVERHEAD)return RLINK_ERR_TOO_LARGE;
 if(srr1_peer_seal(a->session,p,n,frame,sizeof(frame),&frame_n)!=SRR1_PEER_OK)
  return RLINK_ERR_POLICY;
 return srr1_sx1262_send(a->radio,frame,frame_n,RADIO_TIMEOUT_DEFAULT)==0?RLINK_OK:RLINK_ERR_IO;
}
static rlink_status_t receive_packet(void *ctx,uint8_t *out,size_t cap,size_t *out_n) {
 srr1_rlink_sx1262_t *a=(srr1_rlink_sx1262_t *)ctx;
 uint8_t frame[SRR1_SX1262_MAX_PACKET];size_t frame_n=0,plain_n=0;
 int rc;
 if(!a||!a->radio||!a->session||!out||!out_n)return RLINK_ERR_INVALID;
 rc=srr1_sx1262_receive(a->radio,frame,sizeof(frame),&frame_n,
  a->receive_timeout_ms?a->receive_timeout_ms:RADIO_TIMEOUT_DEFAULT);
 if(rc==-2)return RLINK_ERR_UNAVAILABLE;
 if(rc!=0)return RLINK_ERR_IO;
 rc=srr1_peer_open(a->session,frame,frame_n,out,cap,&plain_n);
 if(rc==SRR1_PEER_ERR_REPLAY||rc==SRR1_PEER_ERR_AUTH)return RLINK_ERR_POLICY;
 if(rc!=SRR1_PEER_OK)return RLINK_ERR_TOO_LARGE;
 *out_n=plain_n;return RLINK_OK;
}
static rlink_status_t metrics(void *ctx,rlink_link_metrics_t *o) {
 srr1_rlink_sx1262_t *a=(srr1_rlink_sx1262_t *)ctx;
 if(!a||!a->radio||!o)return RLINK_ERR_INVALID;
 memset(o,0,sizeof(*o));o->valid=1;o->rssi_dbm=a->radio->last_rssi_dbm;
 o->snr_db=a->radio->last_snr_db;o->link_quality_pct=0;
 return RLINK_OK;
}
int srr1_rlink_sx1262_raw_send(srr1_sx1262_t *r,const uint8_t *p,size_t n,uint32_t t) {
 return srr1_sx1262_send(r,p,n,t);
}
int srr1_rlink_sx1262_raw_receive(srr1_sx1262_t *r,uint8_t *p,size_t c,size_t *n,uint32_t t) {
 return srr1_sx1262_receive(r,p,c,n,t);
}

int srr1_rlink_sx1262_handshake(srr1_sx1262_t *r,srr1_peer_session_t *s,
 int initiator,uint32_t timeout_ms) {
 uint8_t local[SRR1_PEER_HELLO_BYTES],remote[SRR1_PEER_HELLO_BYTES];
 size_t n=0;int rc;
 if(!r||!r->initialized||!s||s->state!=0||!timeout_ms)return -1;
 if(initiator) {
  rc=srr1_peer_make_hello(s,local);if(rc!=SRR1_PEER_OK)return rc;
  if(srr1_rlink_sx1262_raw_send(r,local,sizeof(local),timeout_ms)!=0)return -2;
  if(srr1_rlink_sx1262_raw_receive(r,remote,sizeof(remote),&n,timeout_ms)!=0||
     n!=sizeof(remote))return -3;
  return srr1_peer_finish_handshake(s,remote);
 }
 if(srr1_rlink_sx1262_raw_receive(r,remote,sizeof(remote),&n,timeout_ms)!=0||
    n!=sizeof(remote))return -3;
 rc=srr1_peer_accept_hello(s,remote,n,local);if(rc!=SRR1_PEER_OK)return rc;
 return srr1_rlink_sx1262_raw_send(r,local,sizeof(local),timeout_ms)==0?0:-2;
}
\nint srr1_rlink_sx1262_bind(srr1_rlink_sx1262_t *a,srr1_sx1262_t *r,
 srr1_peer_session_t *s,uint32_t iface,uint32_t authority,uint32_t rate) {
 if(!a||!r||!s||!r->initialized||s->state!=2||!iface||!authority)return -1;
 memset(a,0,sizeof(*a));a->radio=r;a->session=s;a->interface_id=iface;
 a->channel_authority_id=authority;a->nominal_rate_bps=rate;
 a->receive_timeout_ms=RADIO_TIMEOUT_DEFAULT;a->encrypted=1;return 0;
}
void srr1_rlink_sx1262_transport(srr1_rlink_sx1262_t *a,rlink_transport_v1_t *t) {
 if(!t) return;\n memset(t,0,sizeof(*t));t->context=a;t->get_capabilities=caps;
 t->send=send_packet;t->receive=receive_packet;t->get_metrics=metrics;
}
