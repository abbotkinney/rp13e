#ifndef SRR1_RLINK_SX1262_H
#define SRR1_RLINK_SX1262_H
#include "rlink/transport.h"
#include "srr1_sx1262.h"
#include "srr1_peer_session.h"
typedef struct {
 srr1_sx1262_t *radio;
 srr1_peer_session_t *session;
 uint32_t interface_id,channel_authority_id,receive_timeout_ms;
 uint32_t nominal_rate_bps;
 uint8_t encrypted;
} srr1_rlink_sx1262_t;
/* Session must already be mutually authenticated. Handshake frames use the
 * raw functions below before enabling the R-LINK packet adapter. */
int srr1_rlink_sx1262_raw_send(srr1_sx1262_t *,const uint8_t *,size_t,uint32_t);
int srr1_rlink_sx1262_raw_receive(srr1_sx1262_t *,uint8_t *,size_t,size_t *,uint32_t);
int srr1_rlink_sx1262_handshake(srr1_sx1262_t *,srr1_peer_session_t *,int initiator,uint32_t timeout_ms);\nint srr1_rlink_sx1262_bind(srr1_rlink_sx1262_t *,srr1_sx1262_t *,
 srr1_peer_session_t *,uint32_t interface_id,uint32_t authority_id,uint32_t nominal_rate_bps);
void srr1_rlink_sx1262_transport(srr1_rlink_sx1262_t *,rlink_transport_v1_t *);
#endif
