#ifndef RP13E_SRR1_PEER_SESSION_H
#define RP13E_SRR1_PEER_SESSION_H
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define SRR1_PEER_ID_BYTES 4u
#define SRR1_PEER_NONCE_BYTES 16u
#define SRR1_PEER_EPHEMERAL_BYTES 32u
#define SRR1_PEER_SIGNATURE_BYTES 64u
#define SRR1_PEER_KEY_BYTES 32u
#define SRR1_PEER_AEAD_NONCE_BYTES 24u
#define SRR1_PEER_TAG_BYTES 16u
#define SRR1_PEER_HELLO_BYTES 126u
#define SRR1_PEER_MAX_FRAME 256u
#define SRR1_PEER_WIRE_OVERHEAD 28u

typedef enum {
    SRR1_PEER_OK = 0, SRR1_PEER_ERR_ARG = -1, SRR1_PEER_ERR_STATE = -2,
    SRR1_PEER_ERR_AUTH = -3, SRR1_PEER_ERR_REPLAY = -4,
    SRR1_PEER_ERR_SIZE = -5, SRR1_PEER_ERR_CRYPTO = -6
} srr1_peer_status_t;

/* Platform crypto must use a CSPRNG, Ed25519 signatures, X25519 DH,
 * BLAKE2b/HKDF-equivalent transcript-bound KDF, and XChaCha20-Poly1305.
 * No insecure fallback implementation is provided. */
typedef struct {
    int (*random)(uint8_t *out, size_t n, void *ctx);
    int (*ephemeral)(uint8_t public_key[32], uint8_t secret_key[32], void *ctx);
    int (*dh)(const uint8_t secret_key[32], const uint8_t peer_public[32],
              uint8_t shared[32], void *ctx);
    int (*sign)(const uint8_t secret_key[64], const uint8_t *message, size_t n, uint8_t signature[64], void *ctx);
    int (*verify)(uint32_t peer_id, const uint8_t *message, size_t n,
                  const uint8_t signature[64], void *ctx);
    int (*derive)(const uint8_t shared[32], const uint8_t *transcript,
                  size_t transcript_n, uint8_t initiator_to_responder[32],
                  uint8_t responder_to_initiator[32], void *ctx);
    int (*seal)(const uint8_t key[32], const uint8_t nonce[24],
                const uint8_t *aad, size_t aad_n, const uint8_t *plain,
                size_t plain_n, uint8_t *cipher, size_t *cipher_n, void *ctx);
    int (*open)(const uint8_t key[32], const uint8_t nonce[24],
                const uint8_t *aad, size_t aad_n, const uint8_t *cipher,
                size_t cipher_n, uint8_t *plain, size_t *plain_n, void *ctx);
    void *ctx;
} srr1_peer_crypto_t;

typedef struct {
    uint32_t local_id, peer_id;
    uint8_t local_signing_public[32], local_signing_secret[64];
    uint8_t ephemeral_public[32], ephemeral_secret[32];
    uint8_t tx_key[32], rx_key[32];
    uint8_t transcript[2u * SRR1_PEER_HELLO_BYTES];
    size_t transcript_n;
    uint64_t tx_sequence, rx_sequence;
    uint8_t state; /* 0 idle, 1 hello sent, 2 established */
    uint8_t initiator;
    const srr1_peer_crypto_t *crypto;
} srr1_peer_session_t;

/* Local signing key is provisioned by the caller; peer verification resolves
 * peer_id through the crypto provider's pinned-key registry. */
int srr1_peer_session_init(srr1_peer_session_t *, uint32_t local_id,
    uint32_t peer_id, const uint8_t local_public[32],
    const uint8_t local_secret[64], const srr1_peer_crypto_t *);
int srr1_peer_make_hello(srr1_peer_session_t *, uint8_t out[SRR1_PEER_HELLO_BYTES]);
int srr1_peer_accept_hello(srr1_peer_session_t *, const uint8_t *hello, size_t n,
    uint8_t response[SRR1_PEER_HELLO_BYTES]);
int srr1_peer_finish_handshake(srr1_peer_session_t *,
    const uint8_t response[SRR1_PEER_HELLO_BYTES]);
int srr1_peer_seal(srr1_peer_session_t *, const uint8_t *plain, size_t plain_n,
    uint8_t *out, size_t out_capacity, size_t *out_n);
int srr1_peer_open(srr1_peer_session_t *, const uint8_t *frame, size_t frame_n,
    uint8_t *plain, size_t plain_capacity, size_t *plain_n);
void srr1_peer_session_clear(srr1_peer_session_t *);

#ifdef __cplusplus
}
#endif
#endif
