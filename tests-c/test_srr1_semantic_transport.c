#include "../srr1/srr1_semantic.h"
#include "../srr1/srr1_transport.h"
#include <assert.h>
#include <string.h>
#include <stdio.h>
typedef struct{uint8_t b[128];size_t n;} mem_t;
static int read_at(size_t o,void*p,size_t n,void*c){mem_t*m=c;if(o+n>m->n)return -1;memcpy(p,m->b+o,n);return 0;}
static int send_frame(void*c,const uint8_t*p,size_t n){mem_t*m=c;if(n>sizeof(m->b))return -1;memcpy(m->b,p,n);m->n=n;return 0;}
int main(void){
 mem_t m={0};srr1_semantic_registry_t r;uint8_t*p=m.b;
 p[0]='S';p[1]='R';p[2]='B';p[3]='1';p[4]=1;p[5]=0;p[6]=0;p[7]=3;p[8]=0;p[9]=0;p[10]=0;p[11]=52;m.n=52;
 /* sensor ID 1; transition ID 2: state 10/event 20; handler ID 3: action 30/capability 40/handler 50 */
 p[16]=0;p[17]=1;p[18]=SRR1_KIND_SENSOR;
 p[28]=0;p[29]=2;p[30]=SRR1_KIND_TRANSITION;p[32]=0;p[33]=10;p[34]=0;p[35]=20;
 p[40]=0;p[41]=3;p[42]=SRR1_KIND_HANDLER;p[44]=0;p[45]=30;p[46]=0;p[47]=40;p[48]=0;p[49]=50;
 assert(srr1_semantic_load(read_at,&m,m.n,&r)==1&&r.definition_count==3);
 assert(srr1_semantic_get(&r,1)!=0);
 assert(srr1_semantic_transition(&r,10,20)->definition_id==2);
 assert(srr1_semantic_handler(&r,30,40)->definition_id==3);
 {srr1_transport_t t={send_frame,0,&m};uint8_t data[3]={1,2,3};uint32_t off;const uint8_t*out;size_t len;
  assert(srr1_transport_send_chunk(&t,256,data,3)==0);
  assert(srr1_transport_parse_chunk(m.b,m.n,&off,&out,&len)==0&&off==256&&len==3&&!memcmp(out,data,3));
 }
 puts("SRR1 semantic bundle and transport contract PASS");return 0;
}
