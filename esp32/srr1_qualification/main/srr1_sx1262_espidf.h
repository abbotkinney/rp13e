#ifndef SRR1_SX1262_ESP_IDF_H
#define SRR1_SX1262_ESP_IDF_H
#include "esp_err.h"
#include "srr1_sx1262.h"
#include "driver/spi_master.h"
typedef struct { spi_device_handle_t spi; spi_host_device_t host; int initialized; } srr1_sx1262_espidf_t;
/* Verified XIAO ESP32-S3 + Wio-SX1262 B2B mapping:
 * SCK7/MISO8/MOSI9, NSS41, RESET42, BUSY40, DIO1 39, RF switch38. */
esp_err_t srr1_sx1262_espidf_open(srr1_sx1262_espidf_t *,srr1_sx1262_t *,
 uint32_t frequency_hz,uint8_t sf,uint8_t bandwidth_code,uint8_t coding_rate,uint8_t power_dbm,uint16_t sync_word);
void srr1_sx1262_espidf_close(srr1_sx1262_espidf_t *);
#endif
