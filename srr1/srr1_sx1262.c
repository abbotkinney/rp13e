#include "srr1_sx1262.h"
#include <string.h>

#define CMD_SET_STANDBY 0x80u
#define CMD_SET_TX 0x83u
#define CMD_SET_RX 0x82u
#define CMD_SET_PACKET_TYPE 0x8Au
#define CMD_SET_RF_FREQUENCY 0x86u
#define CMD_SET_PA_CONFIG 0x95u
#define CMD_SET_TX_PARAMS 0x8Eu
#define CMD_SET_BUFFER_BASE 0x8Fu
#define CMD_SET_MOD_PARAMS 0x8Bu
#define CMD_SET_PACKET_PARAMS 0x8Cu
#define CMD_SET_DIO_IRQ 0x08u
#define CMD_GET_IRQ 0x12u
#define CMD_CLEAR_IRQ 0x02u
#define CMD_GET_RX_STATUS 0x13u
#define CMD_GET_PACKET_STATUS 0x14u
#define CMD_WRITE_BUFFER 0x0Eu
#define CMD_WRITE_REGISTER 0x0Du
#define CMD_READ_BUFFER 0x1Eu
#define IRQ_TX_DONE 0x0001u
#define IRQ_RX_DONE 0x0002u
#define IRQ_TIMEOUT 0x0200u
#define IRQ_CRC_ERROR 0x0040u

static int wait_busy(srr1_sx1262_t *d,uint32_t timeout_ms) {
 uint32_t start=d->hal.millis(d->hal.ctx);
 while(d->hal.busy(d->hal.ctx)) {
  if((uint32_t)(d->hal.millis(d->hal.ctx)-start)>=timeout_ms)return -1;
  d->hal.delay_ms(d->hal.ctx,1);
 }
 return 0;
}
static int write_cmd(srr1_sx1262_t *d,uint8_t op,const uint8_t *p,size_t n) {
 uint8_t b[260];if(n>sizeof(b)-1||(!p&&n)||wait_busy(d,100)!=0)return -1;
 b[0]=op;if(n)memcpy(b+1,p,n);
 if(d->hal.transfer(d->hal.ctx,b,NULL,n+1)!=0)return -1;
 return wait_busy(d,100);
}
static int read_cmd(srr1_sx1262_t *d,uint8_t op,const uint8_t *p,size_t pn,uint8_t *out,size_t n) {
 uint8_t tx[260]={0},rx[260]={0};size_t total=1+pn+1+n;
 if(total>sizeof(tx)||(!p&&pn)||(!out&&n)||wait_busy(d,100)!=0)return -1;
 tx[0]=op;if(pn)memcpy(tx+1,p,pn);
 if(d->hal.transfer(d->hal.ctx,tx,rx,total)!=0||wait_busy(d,100)!=0)return -1;
 if(n) memcpy(out,rx+1+pn+1,n);
 return 0;
}
static int set_standby(srr1_sx1262_t *d) {
 const uint8_t mode=0x00;return write_cmd(d,CMD_SET_STANDBY,&mode,1);
}
static int clear_irq(srr1_sx1262_t *d) {
 const uint8_t b[2]={0xff,0xff};return write_cmd(d,CMD_CLEAR_IRQ,b,2);
}
static int irq_status(srr1_sx1262_t *d,uint16_t *v) {
 uint8_t b[2];if(read_cmd(d,CMD_GET_IRQ,NULL,0,b,2)!=0)return -1;
 *v=(uint16_t)(((uint16_t)b[0]<<8)|b[1]);return 0;
}
static int wait_dio(srr1_sx1262_t *d,uint32_t timeout_ms) {
 uint32_t start=d->hal.millis(d->hal.ctx);
 while(!d->hal.dio1(d->hal.ctx)) {
  if((uint32_t)(d->hal.millis(d->hal.ctx)-start)>=timeout_ms)return -2;
  d->hal.delay_ms(d->hal.ctx,1);
 }
 return 0;
}
int srr1_sx1262_init(srr1_sx1262_t *d,const srr1_sx1262_hal_t *hal,
 uint32_t freq,uint8_t sf,uint8_t bw,uint8_t cr,uint8_t power,uint16_t sync_word) {
 uint8_t b[8];uint64_t frf;
 if(!d||!hal||!hal->transfer||!hal->busy||!hal->dio1||!hal->reset||
    !hal->rf_switch||!hal->delay_ms||!hal->millis||freq<400000000u||
    freq>1000000000u||sf<5||sf>12||cr<1||cr>4||power>14)return -1;
 memset(d,0,sizeof(*d));d->hal=*hal;d->frequency_hz=freq;
 d->spreading_factor=sf;d->bandwidth_code=bw;d->coding_rate=cr;d->power_dbm=power;d->sync_word=sync_word;
 d->hal.reset(d->hal.ctx,0);d->hal.delay_ms(d->hal.ctx,2);
 d->hal.reset(d->hal.ctx,1);d->hal.delay_ms(d->hal.ctx,10);
 if(wait_busy(d,500)!=0)return -1;
 b[0]=0x00;if(write_cmd(d,CMD_SET_STANDBY,b,1)!=0)return -1;
 b[0]=0x01;if(write_cmd(d,CMD_SET_PACKET_TYPE,b,1)!=0)return -1; /* LoRa */
 frf=((uint64_t)freq<<25)/32000000u;
 b[0]=(uint8_t)(frf>>24);b[1]=(uint8_t)(frf>>16);b[2]=(uint8_t)(frf>>8);b[3]=(uint8_t)frf;
 if(write_cmd(d,CMD_SET_RF_FREQUENCY,b,4)!=0)return -1;
 /* SX1262 PA path; board RF switch is separately controlled on GPIO38. */
 b[0]=0x04;b[1]=0x07;b[2]=0x00;b[3]=0x01;
 if(write_cmd(d,CMD_SET_PA_CONFIG,b,4)!=0)return -1;
 b[0]=power;b[1]=0x04;if(write_cmd(d,CMD_SET_TX_PARAMS,b,2)!=0)return -1;
 b[0]=0x00;b[1]=0x00;if(write_cmd(d,CMD_SET_BUFFER_BASE,b,2)!=0)return -1;
 b[0]=sf;b[1]=bw;b[2]=cr;b[3]=0x00;
 if(write_cmd(d,CMD_SET_MOD_PARAMS,b,4)!=0)return -1;
 /* Raw 16-bit LoRa sync word at SX126x register 0x0740. */
 b[0]=0x07;b[1]=0x40;b[2]=(uint8_t)(sync_word>>8);b[3]=(uint8_t)sync_word;
 if(write_cmd(d,CMD_WRITE_REGISTER,b,4)!=0)return -1;
 b[0]=0x00;b[1]=0x08;b[2]=0x00;b[3]=SRR1_SX1262_MAX_PACKET;
 b[4]=0x01;b[5]=0x00;
 if(write_cmd(d,CMD_SET_PACKET_PARAMS,b,6)!=0)return -1;
 /* DIO1: TX_DONE, RX_DONE, TIMEOUT, CRC_ERR. */
 b[0]=0x02;b[1]=0x43;b[2]=0x02;b[3]=0x43;b[4]=0x00;b[5]=0x00;b[6]=0x00;b[7]=0x00;
 if(write_cmd(d,CMD_SET_DIO_IRQ,b,8)!=0)return -1;
 if(set_standby(d)!=0||clear_irq(d)!=0)return -1;
 d->hal.rf_switch(d->hal.ctx,0);d->hal.delay_ms(d->hal.ctx,1);d->initialized=1;return 0;
}
int srr1_sx1262_send(srr1_sx1262_t *d,const uint8_t *packet,size_t n,uint32_t timeout_ms) {
 uint8_t b[257];uint16_t irq;uint32_t ticks;
 if(!d||!d->initialized||!packet||n==0||n>SRR1_SX1262_MAX_PACKET)return -1;
 b[0]=d->tx_base;memcpy(b+1,packet,n);
 if(set_standby(d)!=0||write_cmd(d,CMD_WRITE_BUFFER,b,n+1)!=0||clear_irq(d)!=0)return -1;
 d->hal.rf_switch(d->hal.ctx,1);d->hal.delay_ms(d->hal.ctx,1);
 ticks=timeout_ms?(uint32_t)(((uint64_t)timeout_ms*64u)>0xffffffu?0xffffffu:(uint64_t)timeout_ms*64u):64000u;
 b[0]=(uint8_t)(ticks>>16);b[1]=(uint8_t)(ticks>>8);b[2]=(uint8_t)ticks;
 if(write_cmd(d,CMD_SET_TX,b,3)!=0){d->hal.rf_switch(d->hal.ctx,0);return -1;}
 if(wait_dio(d,timeout_ms?timeout_ms:1000u)!=0){d->hal.rf_switch(d->hal.ctx,0);(void)set_standby(d);return -2;}
 d->hal.rf_switch(d->hal.ctx,0);d->hal.delay_ms(d->hal.ctx,1);
 if(irq_status(d,&irq)!=0||clear_irq(d)!=0)return -1;
 return (irq&IRQ_TX_DONE)?0:-1;
}
int srr1_sx1262_receive(srr1_sx1262_t *d,uint8_t *out,size_t cap,size_t *out_n,uint32_t timeout_ms) {
 uint8_t b[2],status[2],packet_status[3],offset;uint16_t irq;uint32_t ticks;
 if(!d||!d->initialized||!out||!out_n)return -1;
 if(clear_irq(d)!=0)return -1;
 d->hal.rf_switch(d->hal.ctx,0);
 ticks=timeout_ms?(uint32_t)(((uint64_t)timeout_ms*64u)>0xffffffu?0xffffffu:(uint64_t)timeout_ms*64u):0u;
 b[0]=(uint8_t)(ticks>>16);b[1]=(uint8_t)(ticks>>8);status[0]=(uint8_t)ticks;
 {uint8_t rxcmd[3]={b[0],b[1],status[0]};if(write_cmd(d,CMD_SET_RX,rxcmd,3)!=0)return -1;}
 if(wait_dio(d,timeout_ms?timeout_ms:60000u)!=0){(void)set_standby(d);return -2;}
 if(irq_status(d,&irq)!=0||clear_irq(d)!=0)return -1;
 if(irq&IRQ_TIMEOUT)return -2;
 if(!(irq&IRQ_RX_DONE)||(irq&IRQ_CRC_ERROR))return -1;
 if(read_cmd(d,CMD_GET_RX_STATUS,NULL,0,status,2)!=0)return -1;
 if(status[0]==0||status[0]>SRR1_SX1262_MAX_PACKET)return -1;
 if(cap<status[0])return -3;
 offset=status[1];b[0]=offset;
 if(read_cmd(d,CMD_READ_BUFFER,b,1,out,status[0])!=0)return -1;
 *out_n=status[0];
 if(read_cmd(d,CMD_GET_PACKET_STATUS,NULL,0,packet_status,3)==0) {
  d->last_rssi_dbm=(int16_t)(-(int16_t)packet_status[0]/2);
  d->last_snr_db=(int8_t)packet_status[1]/4;
 }
 return 0;
}
