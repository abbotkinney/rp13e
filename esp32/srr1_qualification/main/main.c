#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_timer.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "srr1.h"
#include "srr1_espidf_adapter.h"

static const char *TAG = "srr1_qual";

/* ESP-IDF requires this application entry point to have external linkage. */
void app_main(void) {
    const srr1_instruction_t source = {0x24u, 1u, 4u, 30, 2u};
    const uint8_t expected[SRR1_INSTRUCTION_SIZE] = {0x24u, 0x00u, 0x01u, 0x04u, 0x00u, 0x1eu, 0x00u, 0x02u};
    uint8_t bytes[SRR1_INSTRUCTION_SIZE];
    srr1_instruction_t decoded;
    srr1_espidf_context_t crypto_context;
    srr1_storage_t disabled_storage;
    const srr1_hash_provider_t *sha256 = srr1_espidf_sha256_provider();
    const uint8_t abc[] = {0x61u, 0x62u, 0x63u};
    const uint8_t ed25519_public_key[32] = {
        0xd7u,0x5au,0x98u,0x01u,0x82u,0xb1u,0x0au,0xb7u,
        0xd5u,0x4bu,0xfeu,0xd3u,0xc9u,0x64u,0x07u,0x3au,
        0x0eu,0xe1u,0x72u,0xf3u,0xdau,0xa6u,0x23u,0x25u,
        0xafu,0x02u,0x1au,0x68u,0xf7u,0x07u,0x51u,0x1au
    };
    const uint8_t ed25519_signature[64] = {
        0xe5u,0x56u,0x43u,0x00u,0xc3u,0x60u,0xacu,0x72u,
        0x90u,0x86u,0xe2u,0xccu,0x80u,0x6eu,0x82u,0x8au,
        0x84u,0x87u,0x7fu,0x1eu,0xb8u,0xe5u,0xd9u,0x74u,
        0xd8u,0x73u,0xe0u,0x65u,0x22u,0x49u,0x01u,0x55u,
        0x5fu,0xb8u,0x82u,0x15u,0x90u,0xa3u,0x3bu,0xacu,
        0xc6u,0x1eu,0x39u,0x70u,0x1cu,0xf9u,0xb4u,0x6bu,
        0xd2u,0x5bu,0xf5u,0xf0u,0x59u,0x5bu,0xbeu,0x24u,
        0x65u,0x51u,0x41u,0x43u,0x8eu,0x7au,0x10u,0x0bu
    };
    const uint8_t empty_message = 0u;
    const uint8_t sha256_abc[32] = {
        0xbau,0x78u,0x16u,0xbfu,0x8fu,0x01u,0xcfu,0xeau,
        0x41u,0x41u,0x40u,0xdeu,0x5du,0xaeu,0x22u,0x23u,
        0xb0u,0x03u,0x61u,0xa3u,0x96u,0x17u,0x7au,0x9cu,
        0xb4u,0x10u,0xffu,0x61u,0xf2u,0x00u,0x15u,0xadu
    };
    uint8_t digest[32];
    uint8_t invalid_signature[64];
    const uint32_t iterations = 100000u;
    uint32_t i;
    int64_t start, end;
    size_t free_before = heap_caps_get_free_size(MALLOC_CAP_8BIT);
    size_t min_before = heap_caps_get_minimum_free_size(MALLOC_CAP_8BIT);

    if (srr1_encode(&source, bytes) != 0 ||
        srr1_decode(bytes, &decoded) != 0 ||
        memcmp(bytes, expected, sizeof(expected)) != 0 ||
        decoded.opcode != source.opcode ||
        decoded.sensor_id != source.sensor_id ||
        decoded.op != source.op ||
        decoded.action_id != source.action_id ||
        decoded.threshold != source.threshold ||
        srr1_compare(31, 4, 30) != 1) {
        ESP_LOGE(TAG, "codec self-test failed");
        abort();
    }

    if (srr1_espidf_context_init(&crypto_context) != ESP_OK ||
        sha256->init(&crypto_context) != 0 ||
        sha256->update(abc, sizeof(abc), &crypto_context) != 0 ||
        sha256->final(digest, &crypto_context) != 0 ||
        memcmp(digest, sha256_abc, sizeof(digest)) != 0) {
        ESP_LOGE(TAG, "ESP-IDF mbedTLS SHA-256 known-answer test failed");
        abort();
    }
    ESP_LOGI(TAG, "ESP-IDF mbedTLS SHA-256 known-answer test PASS");
    if (srr1_espidf_set_trusted_public_key(&crypto_context, ed25519_public_key) != ESP_OK ||
        srr1_espidf_ed25519_verify(&empty_message, 0u, ed25519_signature, &crypto_context) != 1) {
        ESP_LOGE(TAG, "libsodium Ed25519 RFC 8032 known-answer test failed");
        abort();
    }
    ESP_LOGI(TAG, "libsodium Ed25519 RFC 8032 known-answer test PASS");
    memcpy(invalid_signature, ed25519_signature, sizeof(invalid_signature));
    invalid_signature[0] ^= 0x01u;
    if (srr1_espidf_ed25519_verify(&empty_message, 0u, invalid_signature, &crypto_context) != 0) {
        ESP_LOGE(TAG, "Ed25519 verifier accepted a modified signature");
        abort();
    }
    srr1_espidf_clear_trusted_public_key(&crypto_context);
    if (srr1_espidf_ed25519_verify(&empty_message, 0u, ed25519_signature, &crypto_context) != 0) {
        ESP_LOGE(TAG, "Ed25519 verifier accepted a signature without a trusted key");
        abort();
    }
    memset(&disabled_storage, 0xa5, sizeof(disabled_storage));
    if (srr1_espidf_storage_init(&crypto_context, &disabled_storage) != ESP_ERR_NOT_SUPPORTED ||
        disabled_storage.read_slot != NULL || disabled_storage.erase_slot != NULL ||
        disabled_storage.write_slot != NULL) {
        ESP_LOGE(TAG, "manifest storage must remain disabled in qualification firmware");
        abort();
    }
    srr1_espidf_context_deinit(&crypto_context);

    start = esp_timer_get_time();
    for (i = 0; i < iterations; i++) {
        if (srr1_decode(bytes, &decoded) != 0) abort();
    }
    end = esp_timer_get_time();

    ESP_LOGI(TAG, "SRR-1 codec PASS; iterations=%" PRIu32, iterations);
    ESP_LOGI(TAG, "instruction=%02x%02x%02x%02x%02x%02x%02x%02x",
             bytes[0], bytes[1], bytes[2], bytes[3],
             bytes[4], bytes[5], bytes[6], bytes[7]);
    ESP_LOGI(TAG, "decode_avg_us=%.4f",
             (double)(end - start) / (double)iterations);
    ESP_LOGI(TAG,
             "heap_free_before=%u heap_min_before=%u heap_free_after=%u heap_min_after=%u",
             (unsigned)free_before, (unsigned)min_before,
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_8BIT),
             (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_8BIT));
    ESP_LOGI(TAG, "task_stack_high_water_words=%u",
             (unsigned)uxTaskGetStackHighWaterMark(NULL));
    ESP_LOGW(TAG,
             "codec-only qualification: no manifest writes, crypto provisioning, OTA or actuator dispatch");

    for (;;) vTaskDelay(pdMS_TO_TICKS(10000));
}
