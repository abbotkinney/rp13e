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

static int flash_begin(void *ctx,uint32_t seq,uint32_t total,const uint8_t digest[32],const uint8_t sig[64]) {
 srr1_flash_stream_sink_t *s=(srr1_flash_stream_sink_t *)ctx;
 return srr1_stream_install_begin(&s->install,s->storage,seq,total,digest,sig,s->hash,s->verify,s->crypto_ctx);
}
static int flash_write(void *ctx,uint32_t off,const uint8_t *data,size_t n) {
 srr1_flash_stream_sink_t *s=(srr1_flash_stream_sink_t *)ctx;
 return srr1_stream_install_write(&s->install,off,data,n);
}
static int flash_finish(void *ctx) { return srr1_stream_install_finish(&((srr1_flash_stream_sink_t *)ctx)->install)==1?0:-1; }
static void flash_abort(void *ctx) { srr1_stream_install_abort(&((srr1_flash_stream_sink_t *)ctx)->install); }
int srr1_flash_stream_sink_init(srr1_flash_stream_sink_t *state,const srr1_storage_t *storage,
 const srr1_hash_provider_t *hash,srr1_verify_fn verify,void *crypto,srr1_stream_sink_t *sink) {
 if(!state||!storage||!hash||!verify||!sink)return -1;
 state->storage=storage;state->hash=hash;state->verify=verify;state->crypto_ctx=crypto;
 sink->begin=flash_begin;sink->write=flash_write;sink->finish=flash_finish;sink->abort=flash_abort;sink->ctx=state;return 0;
}
