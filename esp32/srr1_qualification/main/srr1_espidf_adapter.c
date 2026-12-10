#include "srr1_espidf_adapter.h"

#include <string.h>
#include "esp_partition.h"
#include "sodium.h"

#define SRR1_FLASH_ERASE_SIZE 4096u
#include "esp_log.h"

#ifndef CONFIG_SRR1_ENABLE_MANIFEST_STORAGE
#define CONFIG_SRR1_ENABLE_MANIFEST_STORAGE 0
#endif

#define SRR1_PARTITION_SUBTYPE ((esp_partition_subtype_t)0x40)
#define SRR1_SLOT_A_LABEL "srr_a"
#define SRR1_SLOT_B_LABEL "srr_b"

static const char *TAG = "srr1_adapter";

static int sha_init(void *opaque)
{
    srr1_espidf_context_t *ctx = (srr1_espidf_context_t *)opaque;
    if (ctx == NULL || !ctx->crypto_ready) return -1;
    if (ctx->sha256_ready) {
        mbedtls_sha256_free(&ctx->sha256);
        ctx->sha256_ready = 0;
    }
    mbedtls_sha256_init(&ctx->sha256);
    if (mbedtls_sha256_starts(&ctx->sha256, 0) != 0) {
        mbedtls_sha256_free(&ctx->sha256);
        return -1;
    }
    ctx->sha256_ready = 1;
    return 0;
}

static int sha_update(const uint8_t *data, size_t length, void *opaque)
{
    srr1_espidf_context_t *ctx = (srr1_espidf_context_t *)opaque;
    if (ctx == NULL || !ctx->sha256_ready || (data == NULL && length != 0)) return -1;
    return mbedtls_sha256_update(&ctx->sha256, data, length) == 0 ? 0 : -1;
}

static int sha_final(uint8_t digest[32], void *opaque)
{
    srr1_espidf_context_t *ctx = (srr1_espidf_context_t *)opaque;
    int result;
    if (ctx == NULL || !ctx->sha256_ready || digest == NULL) return -1;
    result = mbedtls_sha256_finish(&ctx->sha256, digest);
    mbedtls_sha256_free(&ctx->sha256);
    ctx->sha256_ready = 0;
    return result == 0 ? 0 : -1;
}

static const srr1_hash_provider_t SHA256_PROVIDER = {
    .init = sha_init,
    .update = sha_update,
    .final = sha_final
};

esp_err_t srr1_espidf_context_init(srr1_espidf_context_t *ctx)
{
    if (ctx == NULL) return ESP_ERR_INVALID_ARG;
    memset(ctx, 0, sizeof(*ctx));
    if (sodium_init() < 0) return ESP_FAIL;
    ctx->crypto_ready = 1;
    return ESP_OK;
}

void srr1_espidf_context_deinit(srr1_espidf_context_t *ctx)
{
    if (ctx == NULL) return;
    if (ctx->sha256_ready) mbedtls_sha256_free(&ctx->sha256);
    ctx->sha256_ready = 0;
    srr1_espidf_clear_trusted_public_key(ctx);
    ctx->crypto_ready = 0;
}

const srr1_hash_provider_t *srr1_espidf_sha256_provider(void)
{
    return &SHA256_PROVIDER;
}

esp_err_t srr1_espidf_set_trusted_public_key(srr1_espidf_context_t *ctx,
                                              const uint8_t public_key[32])
{
    if (ctx == NULL || public_key == NULL) return ESP_ERR_INVALID_ARG;
    if (!ctx->crypto_ready) return ESP_ERR_INVALID_STATE;
    memcpy(ctx->trusted_ed25519_public_key, public_key, 32);
    ctx->trusted_ed25519_public_key_set = 1;
    return ESP_OK;
}

void srr1_espidf_clear_trusted_public_key(srr1_espidf_context_t *ctx)
{
    if (ctx == NULL) return;
    memset(ctx->trusted_ed25519_public_key, 0, sizeof(ctx->trusted_ed25519_public_key));
    ctx->trusted_ed25519_public_key_set = 0;
}

int srr1_espidf_ed25519_verify(const uint8_t *message, size_t message_length,
                               const uint8_t signature[64], void *opaque)
{
    const srr1_espidf_context_t *ctx = (const srr1_espidf_context_t *)opaque;
    if (ctx == NULL || !ctx->crypto_ready || !ctx->trusted_ed25519_public_key_set ||
        message == NULL || signature == NULL || message_length > UINT32_MAX) return 0;
    return crypto_sign_ed25519_verify_detached(signature, message,
                                                (unsigned long long)message_length,
                                                ctx->trusted_ed25519_public_key) == 0;
}

#if CONFIG_SRR1_ENABLE_MANIFEST_STORAGE
static const esp_partition_t *partition_for(const srr1_espidf_context_t *ctx,
                                             unsigned slot)
{
    if (ctx == NULL || slot > 1) return NULL;
    return (const esp_partition_t *)ctx->slot_partition[slot];
}

static int slot_read(unsigned slot, size_t offset, void *data, size_t length,
                     void *opaque)
{
    srr1_espidf_context_t *ctx = (srr1_espidf_context_t *)opaque;
    const esp_partition_t *part = partition_for(ctx, slot);
    if (part == NULL || (data == NULL && length != 0) ||
        offset > part->size || length > part->size - offset) return -1;
    return esp_partition_read(part, offset, data, length) == ESP_OK ? 0 : -1;
}

static int slot_erase(unsigned slot, void *opaque)
{
    srr1_espidf_context_t *ctx = (srr1_espidf_context_t *)opaque;
    const esp_partition_t *part = partition_for(ctx, slot);
    if (part == NULL || (part->address % SRR1_FLASH_ERASE_SIZE) != 0 ||
        (part->size % SRR1_FLASH_ERASE_SIZE) != 0) return -1;
    return esp_partition_erase_range(part, 0, part->size) == ESP_OK ? 0 : -1;
}

static int slot_write(unsigned slot, size_t offset, const void *data,
                      size_t length, void *opaque)
{
    srr1_espidf_context_t *ctx = (srr1_espidf_context_t *)opaque;
    const esp_partition_t *part = partition_for(ctx, slot);
    if (part == NULL || data == NULL || (offset & 3u) != 0 ||
        (length & 3u) != 0 || offset > part->size ||
        length > part->size - offset) return -1;
    return esp_partition_write(part, offset, data, length) == ESP_OK ? 0 : -1;
}

static int slot_flush(unsigned slot, void *opaque)
{
    /* esp_partition_write is synchronous and returns after the flash operation.
       The core additionally performs a complete read-back before commit. */
    return partition_for((const srr1_espidf_context_t *)opaque, slot) != NULL ? 0 : -1;
}
#endif

esp_err_t srr1_espidf_storage_init(srr1_espidf_context_t *ctx,
                                   srr1_storage_t *storage)
{
    if (ctx == NULL || storage == NULL) return ESP_ERR_INVALID_ARG;
#if !CONFIG_SRR1_ENABLE_MANIFEST_STORAGE
    memset(storage, 0, sizeof(*storage));
    ESP_LOGW(TAG, "manifest flash storage disabled by build configuration");
    return ESP_ERR_NOT_SUPPORTED;
#else
    const esp_partition_t *a;
    const esp_partition_t *b;
    if (ctx->slot_partition[0] != NULL || ctx->slot_partition[1] != NULL)
        return ESP_ERR_INVALID_STATE;
    a = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, SRR1_PARTITION_SUBTYPE,
                                 SRR1_SLOT_A_LABEL);
    b = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, SRR1_PARTITION_SUBTYPE,
                                 SRR1_SLOT_B_LABEL);
    if (a == NULL || b == NULL || a->size != b->size ||
        a->size < SRR1_SLOT_HEADER_SIZE + SRR1_STORAGE_CHUNK_SIZE)
        return ESP_ERR_NOT_FOUND;
    /* This adapter currently guarantees four-byte writes only. ESP-IDF encrypted
       partitions require 16-byte write alignment; read-only partitions reject writes.
       Fail closed rather than silently mis-handle either partition mode. */
    if (a->encrypted || b->encrypted || a->readonly || b->readonly)
        return ESP_ERR_NOT_SUPPORTED;
    ctx->slot_partition[0] = a;
    ctx->slot_partition[1] = b;
    memset(storage, 0, sizeof(*storage));
    storage->read_slot = slot_read;
    storage->erase_slot = slot_erase;
    storage->write_slot = slot_write;
    storage->flush_slot = slot_flush;
    storage->ctx = ctx;
    storage->slot_capacity = a->size;
    ESP_LOGW(TAG, "manifest flash adapter enabled; production trust-anchor provisioning and hardware qualification are still required");
    return ESP_OK;
#endif
}
