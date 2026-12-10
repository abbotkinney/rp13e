#include "srr1_peer_session.h"
#include <assert.h>
#include <string.h>

typedef struct { uint8_t peer1,peer2; } mock_ctx_t;
static int rnd(uint8_t *o,size_t n,void *v){static uint8_t x=1;size_t i;(void)v;for(i=0;i<n;i++)o[i]=x++;return 0;}
static int eph(uint8_t p[32],uint8_t s[32],void *v){size_t i;(void)v;for(i=0;i<32;i++)p[i]=s[i]=(uint8_t)(i+1);return 0;}
static int dh(const uint8_t s[32],const uint8_t p[32],uint8_t o[32],void *v){size_t i;(void)s;(void)p;(void)v;for(i=0;i<32;i++)o[i]=0x5a;return 0;}
static int sign(const uint8_t sk[64],const uint8_t *m,size_t n,uint8_t sig[64],void *v){(void)m;(void)n;(void)v;memset(sig,sk[0],64);return 0;}
static int verify(uint32_t id,const uint8_t *m,size_t n,const uint8_t sig[64],void *v){mock_ctx_t *c=v;uint8_t x=id==1?c->peer1:c->peer2;size_t i;(void)m;(void)n;for(i=0;i<64;i++)if(sig[i]!=x)return -1;return 0;}
static int derive(const uint8_t sh[32],const uint8_t *t,size_t n,uint8_t a[32],uint8_t b[32],void *v){size_t i;uint8_t x=0;(void)v;for(i=0;i<n;i++)x=(uint8_t)(x+t[i]);for(i=0;i<32;i++){a[i]=(uint8_t)(sh[0]^x^i);b[i]=(uint8_t)(sh[0]+x+i);}return 0;}
static void tag(const uint8_t k[32],const uint8_t no[24],const uint8_t *a,size_t an,const uint8_t *c,size_t n,uint8_t out[16]){size_t i;uint8_t x=k[0];for(i=0;i<24;i++)x^=no[i];for(i=0;i<an;i++)x^=a[i];for(i=0;i<n;i++)x^=c[i];memset(out,x,16);}
static int seal(const uint8_t k[32],const uint8_t no[24],const uint8_t *a,size_t an,const uint8_t *p,size_t n,uint8_t *c,size_t *cn,void *v){size_t i;(void)v;for(i=0;i<n;i++)c[i]=p[i]^k[0];tag(k,no,a,an,c,n,c+n);*cn=n+16;return 0;}
static int openf(const uint8_t k[32],const uint8_t no[24],const uint8_t *a,size_t an,const uint8_t *c,size_t cn,uint8_t *p,size_t *pn,void *v){uint8_t t[16];size_t i;(void)v;if(cn<16)return -1;tag(k,no,a,an,c,cn-16,t);if(memcmp(t,c+cn-16,16))return -1;for(i=0;i<cn-16;i++)p[i]=c[i]^k[0];*pn=cn-16;return 0;}
int main(void){
 mock_ctx_t mc={0x11,0x22};srr1_peer_crypto_t cr={rnd,eph,dh,sign,verify,derive,seal,openf,&mc};
 srr1_peer_session_t a,b;uint8_t ap[32]={0},as[64]={0},bp[32]={0},bs[64]={0};
 uint8_t hello[SRR1_PEER_HELLO_BYTES],reply[SRR1_PEER_HELLO_BYTES],frame[255],plain[240];
 size_t fn=0,pn=0;const uint8_t msg[]="R-LINK authenticated packet";
 as[0]=0x11;bs[0]=0x22;
 assert(srr1_peer_session_init(&a,1,2,ap,as,&cr)==SRR1_PEER_OK);
 assert(srr1_peer_session_init(&b,2,1,bp,bs,&cr)==SRR1_PEER_OK);
 assert(srr1_peer_make_hello(&a,hello)==SRR1_PEER_OK);
 assert(srr1_peer_accept_hello(&b,hello,sizeof(hello),reply)==SRR1_PEER_OK);
 assert(srr1_peer_finish_handshake(&a,reply)==SRR1_PEER_OK);
 assert(a.state==2&&b.state==2&&!memcmp(a.tx_key,b.rx_key,32)&&!memcmp(a.rx_key,b.tx_key,32));
 assert(srr1_peer_seal(&a,msg,sizeof(msg),frame,sizeof(frame),&fn)==SRR1_PEER_OK);
 assert(srr1_peer_open(&b,frame,fn,plain,sizeof(plain),&pn)==SRR1_PEER_OK);
 assert(pn==sizeof(msg)&&!memcmp(msg,plain,pn));
 assert(srr1_peer_open(&b,frame,fn,plain,sizeof(plain),&pn)==SRR1_PEER_ERR_REPLAY);
 assert(srr1_peer_seal(&a,msg,sizeof(msg),frame,sizeof(frame),&fn)==SRR1_PEER_OK);
 frame[fn-1]^=1;
 assert(srr1_peer_open(&b,frame,fn,plain,sizeof(plain),&pn)==SRR1_PEER_ERR_AUTH);
 srr1_peer_session_clear(&a);srr1_peer_session_clear(&b);
 return 0;
}
