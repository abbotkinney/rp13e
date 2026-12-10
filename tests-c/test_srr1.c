#include "../srr1/srr1.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
int main(void){srr1_instruction_t x={0x24,1,4,30,2},y;uint8_t b[8];assert(!srr1_encode(&x,b));assert(!memcmp(b,"\x24\x00\x01\x04\x00\x1e\x00\x02",8));assert(!srr1_decode(b,&y));assert(y.threshold==30&&y.action_id==2);assert(srr1_compare(31,4,30)==1);x.opcode=64;assert(srr1_encode(&x,b));puts("SRR1 C99 PASS");return 0;}
