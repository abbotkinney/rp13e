#include "srr1_peer_sodium.h"
#include <string.h>
#include "sodium.h"

typedef int (*srr1_peer_key_lookup_fn)(uint32_t peer_id, uint8_t public_key[32], void *ctx);
typedef struct {
    srr1_peer_key_lookup_fn lookup;
    void *lookup_ctx;
} srr1_peer_sodium_context_t;

static int sodium_random(uint8_t *out,size_t n,void *ctx) {
    (void)ctx;if(!out && n)return -1;randombytes_buf(out,n);return 0;
}
static int sodium_ephemeral(uint8_t pk[32],uint8_t sk[32],void *ctx) {
    (void)ctx;return crypto_box_keypair(pk,sk);
}
static int sodium_dh(const uint8_t sk[32],const uint8_t peer[32],uint8_t shared[32],void *ctx) {
    (void)ctx;return crypto_scalarmult_curve25519(shared,sk,peer);
}
static int sodium_sign(const uint8_t sk[64],const uint8_t *m,size_t n,uint8_t sig[64],void *ctx) {
    unsigned long long sig_n=0;(void)ctx;
    if(!m && n)return -1;
    return crypto_sign_ed25519_detached(sig,&sig_n,m,(unsigned long long)n,sk)==0 && sig_n==64 ? 0 : -1;
}
static int sodium_verify(uint32_t id,const uint8_t *m,size_t n,const uint8_t sig[64],void *opaque) {
    srr1_peer_sodium_context_t *c=(srr1_peer_sodium_context_t *)opaque;
    uint8_t pk[32];int rc;
    if(!c || !c->lookup || (!m && n) || c->lookup(id,pk,c->lookup_ctx)!=0)return -1;
    rc=crypto_sign_ed25519_verify_detached(sig,m,(unsigned long long)n,pk);
    sodium_memzero(pk,sizeof(pk));return rc;
}
static int sodium_derive(const uint8_t shared[32],const uint8_t *transcript,size_t n,
    uint8_t i2r[32],uint8_t r2i[32],void *ctx) {
    static const uint8_t domain[]="SRR1/RLINK/SESSION/v1";
    uint8_t material[64],input[544];(void)ctx;
    if(!transcript || n==0 || n>sizeof(input)-(sizeof(domain)-1u))return -1;
    memcpy(input,domain,sizeof(domain)-1u);memcpy(input+sizeof(domain)-1u,transcript,n);
    if(crypto_generichash(material,sizeof(material),input,(unsigned long long)(sizeof(domain)-1u+n),shared,32)!=0) {sodium_memzero(input,sizeof(input));return -1;}
    sodium_memzero(input,sizeof(input));
    memcpy(i2r,material,32);memcpy(r2i,material+32,32);sodium_memzero(material,sizeof(material));return 0;
}
static int sodium_seal(const uint8_t key[32],const uint8_t nonce[24],const uint8_t *aad,size_t aad_n,
    const uint8_t *plain,size_t plain_n,uint8_t *cipher,size_t *cipher_n,void *ctx) {
    unsigned long long n=0;(void)ctx;
    if((!aad && aad_n)||(!plain && plain_n)||!cipher||!cipher_n)return -1;
    if(crypto_aead_xchacha20poly1305_ietf_encrypt(cipher,&n,plain,(unsigned long long)plain_n,
        aad,(unsigned long long)aad_n,NULL,nonce,key)!=0)return -1;
    *cipher_n=(size_t)n;return 0;
}
static int sodium_open(const uint8_t key[32],const uint8_t nonce[24],const uint8_t *aad,size_t aad_n,
    const uint8_t *cipher,size_t cipher_n,uint8_t *plain,size_t *plain_n,void *ctx) {
    unsigned long long n=0;(void)ctx;
    if((!aad && aad_n)||!cipher||!plain||!plain_n)return -1;
    if(crypto_aead_xchacha20poly1305_ietf_decrypt(plain,&n,NULL,cipher,(unsigned long long)cipher_n,
        aad,(unsigned long long)aad_n,nonce,key)!=0)return -1;
    *plain_n=(size_t)n;return 0;
}
int srr1_peer_sodium_provider(srr1_peer_crypto_t *out,srr1_peer_sodium_context_t *ctx,
    srr1_peer_key_lookup_fn lookup,void *lookup_ctx) {
    if(!out || !ctx || !lookup || sodium_init()<0)return -1;
    ctx->lookup=lookup;ctx->lookup_ctx=lookup_ctx;memset(out,0,sizeof(*out));
    out->random=sodium_random;out->ephemeral=sodium_ephemeral;out->dh=sodium_dh;
    out->sign=sodium_sign;out->verify=sodium_verify;out->derive=sodium_derive;
    out->seal=sodium_seal;out->open=sodium_open;out->ctx=ctx;return 0;
}
