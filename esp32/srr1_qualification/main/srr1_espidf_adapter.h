#ifndef SRR1_ESP_IDF_ADAPTER_H
#define SRR1_ESP_IDF_ADAPTER_H

#include "esp_err.h"
#include "srr1.h"
#include "mbedtls/sha256.h"

typedef struct {
    const void *slot_partition[2];
    mbedtls_sha256_context sha256;
    int sha256_ready;
    int crypto_ready;
    uint8_t trusted_ed25519_public_key[32];
    int trusted_ed25519_public_key_set;
} srr1_espidf_context_t;

/* Initializes the vetted ESP-IDF SHA-256 provider. */
esp_err_t srr1_espidf_context_init(srr1_espidf_context_t *ctx);
void srr1_espidf_context_deinit(srr1_espidf_context_t *ctx);
const srr1_hash_provider_t *srr1_espidf_sha256_provider(void);
esp_err_t srr1_espidf_set_trusted_public_key(srr1_espidf_context_t *ctx,
                                              const uint8_t public_key[32]);
void srr1_espidf_clear_trusted_public_key(srr1_espidf_context_t *ctx);
int srr1_espidf_ed25519_verify(const uint8_t *message, size_t message_length,
                               const uint8_t signature[64], void *ctx);

/*
 * Manifest flash access is deliberately disabled by default.
 * This returns ESP_ERR_NOT_SUPPORTED unless CONFIG_SRR1_ENABLE_MANIFEST_STORAGE
 * is explicitly enabled in the project configuration.
 */
esp_err_t srr1_espidf_storage_init(srr1_espidf_context_t *ctx,
                                   srr1_storage_t *storage);

#endif
