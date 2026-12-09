#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "../siphash24.h"
static int fromhex(const char *s, uint8_t *out) {
  int n=0; unsigned x;
  while (*s) { if (sscanf(s,"%2x",&x)!=1) return -1; out[n++]=(uint8_t)x; s+=2; }
  return n;
}
static int check(const char *keyhex,const char *msghex,const char *expected) {
  uint8_t key[16], msg[64], out[8], want[8];
  int kn=fromhex(keyhex,key), mn=fromhex(msghex,msg), wn=fromhex(expected,want);
  if (kn!=16 || mn<0 || wn!=8 || rp13_siphash24_le(key,msg,(size_t)mn,out)!=0) return 1;
  return memcmp(out,want,8)!=0;
}
int main(void) {
  if (check("000102030405060708090a0b0c0d0e0f","000102030405060708090a0b0c0d0e","e545be4961ca29a1")) return 1;
  if (check("000102030405060708090a0b0c0d0e0f","00000001fb180345937dc35343000123000a0101ff80000200030004","593feccbdb0b9dd0")) return 2;
  puts("SipHash-2-4 C99 vectors passed"); return 0;
}
