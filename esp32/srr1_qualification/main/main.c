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

static const char *TAG = "srr1_qual";

/* ESP-IDF requires this application entry point to have external linkage. */
void app_main(void) {
    const srr1_instruction_t source = {0x24u, 1u, 4u, 30, 2u};
    const uint8_t expected[SRR1_INSTRUCTION_SIZE] = {0x24u, 0x00u, 0x01u, 0x04u, 0x00u, 0x1eu, 0x00u, 0x02u};
    uint8_t bytes[SRR1_INSTRUCTION_SIZE];
    srr1_instruction_t decoded;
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
