#include "srr1_peer_session.h"
#include <string.h>

#define H_MAGIC0 'S'
#define H_MAGIC1 'R'
#define H_MAGIC2 'P'
#define H_MAGIC3 '1'
#define D_MAGIC0 'S'
#define D_MAGIC1 'R'
#define D_MAGIC2 'D'
#define D_MAGIC3 '1'
#define HELLO_PREFIX 62u
#define DATA_HEADER 12u

static void put32(uint8_t *p, uint32_t v) {
    p[0]=(uint8_t)(v>>24); p[1]=(uint8_t)(v>>16);
    p[2]=(uint8_t)(v>>8); p[3]=(uint8_t)v;
}
static uint32_t get32(const uint8_t *p) {
    return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];
}
static void put64(uint8_t *p, uint64_t v) {
    unsigned i; for(i=0;i<8;i++) p[i]=(uint8_t)(v>>(56u-8u*i));
}
static uint64_t get64(const uint8_t *p) {
    uint64_t v=0; unsigned i; for(i=0;i<8;i++) v=(v<<8)|p[i]; return v;
}
static int crypto_valid(const srr1_peer_crypto_t *c) {
    return c && c->random && c->ephemeral && c->dh && c->sign &&
        c->verify && c->derive && c->seal && c->open;
}
static void hello_prefix(srr1_peer_session_t *s, uint8_t *p, uint8_t type) {
    p[0]=H_MAGIC0;p[1]=H_MAGIC1;p[2]=H_MAGIC2;p[3]=H_MAGIC3;
    p[4]=1u;p[5]=type;put32(p+6,s->local_id);put32(p+10,s->peer_id);
    memcpy(p+14,s->ephemeral_public,32);
}
int srr1_peer_session_init(srr1_peer_session_t *s, uint32_t local_id,
    uint32_t peer_id, const uint8_t local_public[32],
    const uint8_t local_secret[64], const srr1_peer_crypto_t *crypto) {
    if(!s || !local_id || !peer_id || local_id==peer_id || !local_public ||
       !local_secret || !crypto_valid(crypto)) return SRR1_PEER_ERR_ARG;
    memset(s,0,sizeof(*s)); s->local_id=local_id;s->peer_id=peer_id;
    memcpy(s->local_signing_public,local_public,32);
    memcpy(s->local_signing_secret,local_secret,64);s->crypto=crypto;
    return SRR1_PEER_OK;
}
int srr1_peer_make_hello(srr1_peer_session_t *s, uint8_t out[SRR1_PEER_HELLO_BYTES]) {
    if(!s || !out || !crypto_valid(s->crypto) || s->state!=0) return SRR1_PEER_ERR_STATE;
    if(s->crypto->ephemeral(s->ephemeral_public,s->ephemeral_secret,s->crypto->ctx)!=0 ||
       s->crypto->random(out+46,16,s->crypto->ctx)!=0) return SRR1_PEER_ERR_CRYPTO;
    hello_prefix(s,out,1u);
    if(s->crypto->sign(s->local_signing_secret,out,HELLO_PREFIX,out+HELLO_PREFIX,s->crypto->ctx)!=0)
        return SRR1_PEER_ERR_CRYPTO;
    memcpy(s->transcript,out,SRR1_PEER_HELLO_BYTES);
    s->transcript_n=SRR1_PEER_HELLO_BYTES;s->initiator=1;s->state=1;
    return SRR1_PEER_OK;
}
static int parse_hello(const uint8_t *p,size_t n,uint8_t expected_type,
                       uint32_t local,uint32_t peer) {
    if(!p || n!=SRR1_PEER_HELLO_BYTES || p[0]!=H_MAGIC0 || p[1]!=H_MAGIC1 ||
       p[2]!=H_MAGIC2 || p[3]!=H_MAGIC3 || p[4]!=1u || p[5]!=expected_type ||
       get32(p+6)!=peer || get32(p+10)!=local) return 0;
    return 1;
}
static int derive_session(srr1_peer_session_t *s,const uint8_t peer_ephemeral[32]) {
    uint8_t shared[32],i2r[32],r2i[32];
    int rc=s->crypto->dh(s->ephemeral_secret,peer_ephemeral,shared,s->crypto->ctx);
    if(rc==0) rc=s->crypto->derive(shared,s->transcript,s->transcript_n,i2r,r2i,s->crypto->ctx);
    memset(shared,0,sizeof(shared));
    memset(s->ephemeral_secret,0,sizeof(s->ephemeral_secret));
    if(rc!=0) {
        memset(i2r,0,sizeof(i2r));memset(r2i,0,sizeof(r2i));
        memset(s->local_signing_secret,0,sizeof(s->local_signing_secret));
        return SRR1_PEER_ERR_CRYPTO;
    }
    if(s->initiator) {memcpy(s->tx_key,i2r,32);memcpy(s->rx_key,r2i,32);}
    else {memcpy(s->tx_key,r2i,32);memcpy(s->rx_key,i2r,32);}
    memset(i2r,0,sizeof(i2r));memset(r2i,0,sizeof(r2i));
    memset(s->local_signing_secret,0,sizeof(s->local_signing_secret));
    s->state=2;s->tx_sequence=0;s->rx_sequence=0;
    return SRR1_PEER_OK;
}
int srr1_peer_accept_hello(srr1_peer_session_t *s,const uint8_t *hello,size_t n,
    uint8_t response[SRR1_PEER_HELLO_BYTES]) {
    if(!s || !response || !crypto_valid(s->crypto) || s->state!=0)
        return SRR1_PEER_ERR_STATE;
    if(!parse_hello(hello,n,1u,s->local_id,s->peer_id)) return SRR1_PEER_ERR_ARG;
    if(s->crypto->verify(s->peer_id,hello,HELLO_PREFIX,hello+HELLO_PREFIX,s->crypto->ctx)!=0)
        return SRR1_PEER_ERR_AUTH;
    if(s->crypto->ephemeral(s->ephemeral_public,s->ephemeral_secret,s->crypto->ctx)!=0 ||
       s->crypto->random(response+46,16,s->crypto->ctx)!=0) return SRR1_PEER_ERR_CRYPTO;
    s->initiator=0;hello_prefix(s,response,2u);
    memcpy(s->transcript,hello,SRR1_PEER_HELLO_BYTES);
    memcpy(s->transcript+SRR1_PEER_HELLO_BYTES,response,HELLO_PREFIX);
    s->transcript_n=SRR1_PEER_HELLO_BYTES+HELLO_PREFIX;
    if(s->crypto->sign(s->local_signing_secret,response,HELLO_PREFIX,
        response+HELLO_PREFIX,s->crypto->ctx)!=0) return SRR1_PEER_ERR_CRYPTO;
    memcpy(s->transcript+SRR1_PEER_HELLO_BYTES+HELLO_PREFIX,
        response+HELLO_PREFIX,64);
    s->transcript_n=2u*SRR1_PEER_HELLO_BYTES;
    return derive_session(s,hello+14);
}
int srr1_peer_finish_handshake(srr1_peer_session_t *s,
    const uint8_t response[SRR1_PEER_HELLO_BYTES]) {
    if(!s || !response || !crypto_valid(s->crypto) || s->state!=1 || !s->initiator)
        return SRR1_PEER_ERR_STATE;
    if(!parse_hello(response,SRR1_PEER_HELLO_BYTES,2u,s->local_id,s->peer_id))
        return SRR1_PEER_ERR_ARG;
    if(s->crypto->verify(s->peer_id,response,HELLO_PREFIX,
        response+HELLO_PREFIX,s->crypto->ctx)!=0) return SRR1_PEER_ERR_AUTH;
    memcpy(s->transcript+SRR1_PEER_HELLO_BYTES,response,SRR1_PEER_HELLO_BYTES);
    s->transcript_n=2u*SRR1_PEER_HELLO_BYTES;
    return derive_session(s,response+14);
}
static void make_nonce(const srr1_peer_session_t *s,uint64_t seq,uint8_t n[24]) {
    /* Initiator's fresh 128-bit challenge salts both directional nonce spaces. */
    memcpy(n,s->transcript+46,16);
    put64(n+16,seq);
}
int srr1_peer_seal(srr1_peer_session_t *s,const uint8_t *plain,size_t plain_n,
    uint8_t *out,size_t cap,size_t *out_n) {
    uint8_t nonce[24];size_t cipher_n=0;uint64_t seq;
    if(!s || !out || !out_n || (!plain && plain_n) || s->state!=2)
        return SRR1_PEER_ERR_STATE;
    if(plain_n>SRR1_PEER_MAX_FRAME-DATA_HEADER-SRR1_PEER_TAG_BYTES ||
       cap<DATA_HEADER+plain_n+SRR1_PEER_TAG_BYTES || s->tx_sequence==UINT64_MAX)
        return SRR1_PEER_ERR_SIZE;
    seq=++s->tx_sequence;out[0]=D_MAGIC0;out[1]=D_MAGIC1;out[2]=D_MAGIC2;out[3]=D_MAGIC3;
    put64(out+4,seq);make_nonce(s,seq,nonce);
    if(s->crypto->seal(s->tx_key,nonce,out,DATA_HEADER,plain,plain_n,
        out+DATA_HEADER,&cipher_n,s->crypto->ctx)!=0 ||
        cipher_n!=plain_n+SRR1_PEER_TAG_BYTES) return SRR1_PEER_ERR_CRYPTO;
    *out_n=DATA_HEADER+cipher_n;return SRR1_PEER_OK;
}
int srr1_peer_open(srr1_peer_session_t *s,const uint8_t *frame,size_t frame_n,
    uint8_t *plain,size_t cap,size_t *plain_n) {
    uint8_t nonce[24];uint64_t seq;size_t n=0;
    if(!s || !frame || !plain || !plain_n || s->state!=2) return SRR1_PEER_ERR_STATE;
    if(frame_n<DATA_HEADER+SRR1_PEER_TAG_BYTES || frame_n>SRR1_PEER_MAX_FRAME ||
       frame[0]!=D_MAGIC0 || frame[1]!=D_MAGIC1 || frame[2]!=D_MAGIC2 || frame[3]!=D_MAGIC3)
        return SRR1_PEER_ERR_ARG;
    seq=get64(frame+4);
    if(seq==0 || seq<=s->rx_sequence) return SRR1_PEER_ERR_REPLAY;
    if(cap<frame_n-DATA_HEADER-SRR1_PEER_TAG_BYTES) return SRR1_PEER_ERR_SIZE;
    make_nonce(s,seq,nonce);
    if(s->crypto->open(s->rx_key,nonce,frame,DATA_HEADER,frame+DATA_HEADER,
        frame_n-DATA_HEADER,plain,&n,s->crypto->ctx)!=0) return SRR1_PEER_ERR_AUTH;
    s->rx_sequence=seq;*plain_n=n;return SRR1_PEER_OK;
}
void srr1_peer_session_clear(srr1_peer_session_t *s) {
    if(s) {volatile uint8_t *p=(volatile uint8_t *)s;size_t i;
        for(i=0;i<sizeof(*s);i++) p[i]=0;}
}
