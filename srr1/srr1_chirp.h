#ifndef RP13E_SRR1_CHIRP_H
#define RP13E_SRR1_CHIRP_H
#include "srr1_peer_session.h"
#ifdef __cplusplus
extern "C" {
#endif

/* CHIRP: Chirp Handshake, Identity, Rights & Permissions.
 * Capability leases are local authorization state bound to one authenticated
 * peer-session transcript. Wire messages carrying requests/proofs/grants MUST
 * travel inside srr1_peer_seal/open (or an equivalent authenticated channel).
 */
#define SRR1_CHIRP_MAX_LEASES 16u
#define SRR1_CHIRP_CHALLENGE_BYTES 16u
#define SRR1_CHIRP_TRANSCRIPT_MAX (2u * SRR1_PEER_HELLO_BYTES)

typedef enum {
 SRR1_CHIRP_OK=0, SRR1_CHIRP_ERR_ARG=-1, SRR1_CHIRP_ERR_STATE=-2,
 SRR1_CHIRP_ERR_AUTH=-3, SRR1_CHIRP_ERR_POLICY=-4,
 SRR1_CHIRP_ERR_EXPIRED=-5, SRR1_CHIRP_ERR_FULL=-6,
 SRR1_CHIRP_ERR_NOT_FOUND=-7
} srr1_chirp_status_t;

typedef struct {
 uint32_t capability_id;
 uint16_t test_id;
 uint16_t reserved;
 uint8_t challenge[SRR1_CHIRP_CHALLENGE_BYTES];
 uint64_t deadline_ms;
} srr1_chirp_test_t;

typedef struct {
 uint32_t peer_id;
 uint32_t capability_id;
 uint16_t test_id;
 uint16_t reserved;
 uint64_t issued_at_ms;
 uint64_t expires_at_ms;
 uint8_t challenge[SRR1_CHIRP_CHALLENGE_BYTES];
} srr1_chirp_lease_t;

/* Verify the proof of the requested action. The verifier must check the exact
 * challenge, test ID and capability semantics; it must not trust a peer-supplied
 * "passed" flag. Policy runs only after proof verification. */
typedef int (*srr1_chirp_verify_fn)(uint32_t peer_id, uint32_t capability_id,
 uint16_t test_id, const uint8_t challenge[SRR1_CHIRP_CHALLENGE_BYTES],
 const uint8_t *proof, size_t proof_n, void *ctx);
typedef int (*srr1_chirp_policy_fn)(uint32_t peer_id, uint32_t capability_id,
 uint16_t test_id, uint64_t now_ms, uint64_t *lease_duration_ms, void *ctx);

typedef struct {
 const srr1_peer_session_t *session;
 uint32_t peer_id;
 uint8_t transcript[SRR1_CHIRP_TRANSCRIPT_MAX];
 size_t transcript_n;
 uint8_t pending;
 srr1_chirp_test_t test;
 srr1_chirp_lease_t leases[SRR1_CHIRP_MAX_LEASES];
 size_t lease_count;
 srr1_chirp_verify_fn verify;
 srr1_chirp_policy_fn policy;
 void *ctx;
} srr1_chirp_t;

int srr1_chirp_init(srr1_chirp_t *c, const srr1_peer_session_t *session,
 srr1_chirp_verify_fn verify, srr1_chirp_policy_fn policy, void *ctx);
int srr1_chirp_begin_test(srr1_chirp_t *c, uint32_t capability_id,
 uint16_t test_id, uint64_t now_ms, uint64_t test_window_ms,
 srr1_chirp_test_t *out);
int srr1_chirp_complete_test(srr1_chirp_t *c, const uint8_t *proof,
 size_t proof_n, uint64_t now_ms, srr1_chirp_lease_t *out);
int srr1_chirp_check(const srr1_chirp_t *c, uint32_t capability_id,
 uint64_t now_ms);
int srr1_chirp_revoke(srr1_chirp_t *c, uint32_t capability_id);
void srr1_chirp_expire(srr1_chirp_t *c, uint64_t now_ms);
void srr1_chirp_clear(srr1_chirp_t *c);

#ifdef __cplusplus
}
#endif
#endif
