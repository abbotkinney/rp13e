#include "../srr1/srr1.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static void vector(srr1_instruction_t x,const uint8_t expected[8]){uint8_t b[8];srr1_instruction_t y;assert(!srr1_encode(&x,b));assert(!memcmp(b,expected,8));assert(!srr1_decode(b,&y));assert(y.opcode==x.opcode&&y.sensor_id==x.sensor_id&&y.op==x.op&&y.threshold==x.threshold&&y.action_id==x.action_id);}
int main(void){const uint8_t v1[8]={0x24,0,1,4,0,30,0,2},v2[8]={0,0xff,0xff,2,0x80,0,0,1},v3[8]={0x3f,0x80,0,5,0x7f,0xff,0xff,0xff};srr1_instruction_t x={0x24,1,4,30,2};vector(x,v1);x.opcode=0;x.sensor_id=65535;x.op=2;x.threshold=-32768;x.action_id=1;vector(x,v2);x.opcode=63;x.sensor_id=32768;x.op=5;x.threshold=32767;x.action_id=65535;vector(x,v3);assert(srr1_compare(31,4,30)==1);assert(srr1_compare(20,4,30)==0);x.opcode=64;{uint8_t b[8];assert(srr1_encode(&x,b));}puts("SRR1 C99 golden vectors PASS");return 0;}
