#ifndef SRR1_SX1262_H
#define SRR1_SX1262_H
#include <stddef.h>
#include <stdint.h>
#define SRR1_SX1262_MAX_PACKET 255u
typedef struct {
 int (*transfer)(void *ctx,const uint8_t *tx,uint8_t *rx,size_t n);
 int (*busy)(void *ctx);
 int (*dio1)(void *ctx);
 void (*reset)(void *ctx,int high);
 void (*rf_switch)(void *ctx,int transmit);
 void (*delay_ms)(void *ctx,uint32_t ms);
 uint32_t (*millis)(void *ctx);
 void *ctx;
} srr1_sx1262_hal_t;
typedef struct {
 srr1_sx1262_hal_t hal;
 uint32_t frequency_hz;
 uint8_t spreading_factor,bandwidth_code,coding_rate,power_dbm;\n uint16_t sync_word;
 uint8_t tx_base,rx_base;
 int16_t last_rssi_dbm;
 int8_t last_snr_db;
 uint8_t initialized;
} srr1_sx1262_t;
int srr1_sx1262_init(srr1_sx1262_t *,const srr1_sx1262_hal_t *,
 uint32_t frequency_hz,uint8_t sf,uint8_t bandwidth_code,uint8_t coding_rate,uint8_t power_dbm,uint16_t sync_word);
int srr1_sx1262_send(srr1_sx1262_t *,const uint8_t *,size_t,uint32_t timeout_ms);
int srr1_sx1262_receive(srr1_sx1262_t *,uint8_t *,size_t,size_t *,uint32_t timeout_ms);
#endif
