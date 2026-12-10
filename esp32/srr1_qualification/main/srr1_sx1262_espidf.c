#include "srr1_sx1262_espidf.h"
#include <string.h>
#include "driver/gpio.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#define PIN_SCK 7
#define PIN_MISO 8
#define PIN_MOSI 9
#define PIN_NSS 41
#define PIN_RESET 42
#define PIN_BUSY 40
#define PIN_DIO1 39
#define PIN_RF_SWITCH 38
static int hal_transfer(void *ctx,const uint8_t *tx,uint8_t *rx,size_t n) {
 srr1_sx1262_espidf_t *p=(srr1_sx1262_espidf_t *)ctx;
 spi_transaction_t t;esp_err_t e;
 if(!p||!p->spi||!tx||!n||n>260)return -1;
 memset(&t,0,sizeof(t));t.length=n*8;t.tx_buffer=tx;t.rx_buffer=rx;
 gpio_set_level(PIN_NSS,0);e=spi_device_polling_transmit(p->spi,&t);
 gpio_set_level(PIN_NSS,1);return e==ESP_OK?0:-1;
}
static int hal_busy(void *ctx){(void)ctx;return gpio_get_level(PIN_BUSY);}
static int hal_dio1(void *ctx){(void)ctx;return gpio_get_level(PIN_DIO1);}
static void hal_reset(void *ctx,int high){(void)ctx;gpio_set_level(PIN_RESET,high?1:0);}
static void hal_rf(void *ctx,int tx){(void)ctx;gpio_set_level(PIN_RF_SWITCH,tx?1:0);}
static void hal_delay(void *ctx,uint32_t ms){(void)ctx;vTaskDelay(pdMS_TO_TICKS(ms));}
static uint32_t hal_millis(void *ctx){(void)ctx;return (uint32_t)(esp_timer_get_time()/1000);}
esp_err_t srr1_sx1262_espidf_open(srr1_sx1262_espidf_t *p,srr1_sx1262_t *radio,
 uint32_t freq,uint8_t sf,uint8_t bw,uint8_t cr,uint8_t power,uint16_t sync_word) {
 spi_bus_config_t bus={0};spi_device_interface_config_t dev={0};
 srr1_sx1262_hal_t hal;
 if(!p||!radio) return ESP_ERR_INVALID_ARG;\n memset(p,0,sizeof(*p));p->host=SPI2_HOST;
 gpio_reset_pin(PIN_NSS);gpio_reset_pin(PIN_RESET);gpio_reset_pin(PIN_RF_SWITCH);
 gpio_set_direction(PIN_NSS,GPIO_MODE_OUTPUT);gpio_set_direction(PIN_RESET,GPIO_MODE_OUTPUT);
 gpio_set_direction(PIN_RF_SWITCH,GPIO_MODE_OUTPUT);
 gpio_set_direction(PIN_BUSY,GPIO_MODE_INPUT);gpio_set_direction(PIN_DIO1,GPIO_MODE_INPUT);
 gpio_set_level(PIN_NSS,1);gpio_set_level(PIN_RESET,1);gpio_set_level(PIN_RF_SWITCH,0);
 bus.mosi_io_num=PIN_MOSI;bus.miso_io_num=PIN_MISO;bus.sclk_io_num=PIN_SCK;
 bus.quadwp_io_num=-1;bus.quadhd_io_num=-1;bus.max_transfer_sz=260;
 if(spi_bus_initialize(p->host,&bus,SPI_DMA_CH_AUTO)!=ESP_OK)return ESP_FAIL;
 dev.clock_speed_hz=8000000;dev.mode=0;dev.spics_io_num=-1;dev.queue_size=1;
 if(spi_bus_add_device(p->host,&dev,&p->spi)!=ESP_OK){spi_bus_free(p->host);return ESP_FAIL;}
 p->initialized=1;memset(&hal,0,sizeof(hal));hal.transfer=hal_transfer;hal.busy=hal_busy;
 hal.dio1=hal_dio1;hal.reset=hal_reset;hal.rf_switch=hal_rf;
 hal.delay_ms=hal_delay;hal.millis=hal_millis;hal.ctx=p;
 if(srr1_sx1262_init(radio,&hal,freq,sf,bw,cr,power,sync_word)!=0) {
  srr1_sx1262_espidf_close(p);return ESP_FAIL;
 }
 return ESP_OK;
}
void srr1_sx1262_espidf_close(srr1_sx1262_espidf_t *p) {
 if(!p||!p->initialized)return;
 if(p->spi){spi_bus_remove_device(p->spi);p->spi=NULL;}
 spi_bus_free(p->host);p->initialized=0;
 gpio_set_level(PIN_RF_SWITCH,0);gpio_set_level(PIN_NSS,1);
}
