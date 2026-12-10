#include "srr1_stream.h"
int srr1_transport_receive_bundle(const srr1_transport_t*t,const srr1_stream_sink_t*s,
 uint32_t seq,uint32_t total,const uint8_t digest[32],const uint8_t sig[64],uint32_t timeout){
 uint8_t frame[SRR1_TRANSPORT_MAX_FRAME];uint32_t expected=0;int rc;
 if(!t||!t->receive||!s||!s->begin||!s->write||!s->finish||!s->abort||!seq||!total||!digest||!sig)return -1;
 if(s->begin(s->ctx,seq,total,digest,sig))return -2;
 while(expected<total){size_t frame_len=0,payload_len=0;uint32_t offset;const uint8_t*payload;
  rc=t->receive(t->ctx,frame,sizeof(frame),&frame_len,timeout);
  if(rc||srr1_transport_parse_chunk(frame,frame_len,&offset,&payload,&payload_len)||offset!=expected||payload_len==0||payload_len>total-expected||s->write(s->ctx,offset,payload,payload_len)){s->abort(s->ctx);return -3;}
  expected+=(uint32_t)payload_len;
 }
 if(s->finish(s->ctx)){s->abort(s->ctx);return -4;}
 return 1;
}
