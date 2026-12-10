#include "../srr1/srr1_node.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define SLOT_BYTES 1024u
typedef struct{uint8_t slots[2][SLOT_BYTES],durable[2][SLOT_BYTES];int fail_at,operations;uint32_t state[8];} fixture_t;
static int tick(fixture_t*f){f->operations++;return f->fail_at>0&&f->operations==f->fail_at;}
static int rd(unsigned s,size_t o,void*p,size_t n,void*c){fixture_t*f=c;if(s>1||o+n>SLOT_BYTES||tick(f))return-1;memcpy(p,f->slots[s]+o,n);return 0;}
static int er(unsigned s,void*c){fixture_t*f=c;if(s>1||tick(f))return-1;memset(f->slots[s],0xff,SLOT_BYTES);return 0;}
static int wr(unsigned s,size_t o,const void*p,size_t n,void*c){fixture_t*f=c;if(s>1||o+n>SLOT_BYTES||(o&3u)||(n&3u)||tick(f))return-1;memcpy(f->slots[s]+o,p,n);return 0;}
static int fl(unsigned s,void*c){fixture_t*f=c;if(s>1||tick(f))return-1;memcpy(f->durable[s],f->slots[s],SLOT_BYTES);return 0;}
static void reboot(fixture_t*f){memcpy(f->slots,f->durable,sizeof(f->slots));f->fail_at=0;f->operations=0;}
static int hi(void*c){fixture_t*f=c;unsigned i;for(i=0;i<8;i++)f->state[i]=2166136261u^(i*0x9e3779b9u);return 0;}
static int hu(const uint8_t*p,size_t n,void*c){fixture_t*f=c;size_t i;unsigned j;if(n>SRR1_STORAGE_CHUNK_SIZE)return-1;for(i=0;i<n;i++)for(j=0;j<8;j++)f->state[j]=(f->state[j]^((uint32_t)p[i]+j))*16777619u;return 0;}
static int hf(uint8_t o[32],void*c){fixture_t*f=c;unsigned i;for(i=0;i<8;i++){o[4*i]=(uint8_t)(f->state[i]>>24);o[4*i+1]=(uint8_t)(f->state[i]>>16);o[4*i+2]=(uint8_t)(f->state[i]>>8);o[4*i+3]=(uint8_t)f->state[i];}return 0;}
static int verify(const uint8_t*m,size_t n,const uint8_t sig[64],void*c){(void)m;(void)c;return n==40&&sig[0]==0x5a;}
typedef struct {uint8_t bytes[1024];size_t length;} transfer_t;
static int emit_chunk(uint32_t offset,const uint8_t *data,size_t length,void *ctx){transfer_t*t=ctx;if(offset!=t->length||length>sizeof(t->bytes)-t->length)return -1;memcpy(t->bytes+t->length,data,length);t->length+=length;return 0;}
static int authorize_peer(const srr1_node_hello_t *hello,void *ctx){(void)hello;(void)ctx;return 1;}
static void make_digest(const uint8_t*p,size_t n,uint8_t o[32],fixture_t*f){size_t off=0;hi(f);while(off<n){size_t z=n-off;if(z>SRR1_STORAGE_CHUNK_SIZE)z=SRR1_STORAGE_CHUNK_SIZE;assert(!hu(p+off,z,f));off+=z;}hf(o,f);}
static void vector(srr1_instruction_t x,const uint8_t e[8]){uint8_t b[8];srr1_instruction_t y;assert(!srr1_encode(&x,b));assert(!memcmp(b,e,8));assert(!srr1_decode(b,&y));assert(y.opcode==x.opcode&&y.sensor_id==x.sensor_id&&y.op==x.op&&y.threshold==x.threshold&&y.action_id==x.action_id);}
int main(void){
 const uint8_t v1[8]={0x24,0,1,4,0,30,0,2},v2[8]={0,0xff,0xff,2,0x80,0,0,1},v3[8]={0x3f,0x80,0,5,0x7f,0xff,0xff,0xff};
 fixture_t f,g; srr1_storage_t st,st_b; srr1_hash_provider_t hp={hi,hu,hf};uint8_t payload[701],dg[32],sig[64],hello_wire[SRR1_NODE_HELLO_SIZE],peer_wire[SRR1_NODE_HELLO_SIZE];unsigned active=99;size_t i;srr1_manifest_info_t info;srr1_instruction_t x={0x24,1,4,30,2};srr1_node_t node_a,node_b;srr1_node_hello_t remote;transfer_t transfer;
 memset(&f,0,sizeof(f));memset(f.slots,0xff,sizeof(f.slots));memset(f.durable,0xff,sizeof(f.durable));memset(&st,0,sizeof(st));st.read_slot=rd;st.erase_slot=er;st.write_slot=wr;st.flush_slot=fl;st.ctx=&f;st.slot_capacity=SLOT_BYTES;memset(sig,0,sizeof(sig));sig[0]=0x5a;
 for(i=0;i<sizeof(payload);i++)payload[i]=(uint8_t)(i*17u);
 vector(x,v1);x.opcode=0;x.sensor_id=65535;x.op=2;x.threshold=-32768;x.action_id=1;vector(x,v2);x.opcode=63;x.sensor_id=32768;x.op=5;x.threshold=32767;x.action_id=65535;vector(x,v3);
 assert(srr1_compare(31,4,30)==1&&srr1_compare(20,4,30)==0);x.opcode=64;{uint8_t b[8];assert(srr1_encode(&x,b));}
 make_digest(payload,sizeof(payload),dg,&f);assert(srr1_install_manifest(&st,1,payload,sizeof(payload),dg,sig,&hp,verify,&f,&active)==1&&active==0);
 assert(srr1_load_manifest(&st,&hp,verify,&f,&active,&info)==1&&active==0&&info.sequence==1&&info.payload_len==sizeof(payload));
 /* Full host-simulated node A -> node B signed manifest exchange. */
 assert(srr1_node_boot(&node_a,&st,&hp,verify,&f)==1);
 assert(srr1_node_make_hello(&node_a,hello_wire)==0);
 assert(srr1_node_parse_hello(hello_wire,&remote)==0);
 memset(&transfer,0,sizeof(transfer));
 assert(srr1_node_export(&node_a,emit_chunk,&transfer)==0&&transfer.length==sizeof(payload));
 memset(&g,0,sizeof(g));memset(g.slots,0xff,sizeof(g.slots));memset(g.durable,0xff,sizeof(g.durable));
 st_b=st;st_b.ctx=&g;
 assert(srr1_node_boot(&node_b,&st_b,&hp,verify,&g)==0);
 assert(srr1_node_accept_manifest(&node_b,&remote,transfer.bytes,transfer.length,sig,authorize_peer,NULL)==1);
 assert(srr1_node_make_hello(&node_b,peer_wire)==0);
 assert(srr1_node_parse_hello(peer_wire,&remote)==0);
 assert(srr1_node_compare_peer(&node_a,&remote)==SRR1_PEER_SHARED_DICTIONARY);
 assert(srr1_install_manifest(&st,1,payload,sizeof(payload),dg,sig,&hp,verify,&f,&active)==-4);
 payload[0]^=1;assert(srr1_install_manifest(&st,2,payload,sizeof(payload),dg,sig,&hp,verify,&f,&active)==-2);payload[0]^=1;
 sig[0]=0;assert(srr1_install_manifest(&st,2,payload,sizeof(payload),dg,sig,&hp,verify,&f,&active)==-5);sig[0]=0x5a;
 /* Simulate a reset after every storage operation; only a durably committed new slot may win. */
 for(i=1;i<=21;i++){fixture_t t=f;srr1_storage_t ts=st;unsigned before=0;ts.ctx=&t;t.fail_at=(int)i;t.operations=0;
   (void)srr1_install_manifest(&ts,2,payload,sizeof(payload),dg,sig,&hp,verify,&t,&before);reboot(&t);
   assert(srr1_load_manifest(&ts,&hp,verify,&t,&before,&info)==1);
   assert(info.sequence==(i<18?1u:2u));
 }
 /* Payload tampering is rejected by both CRC and digest checks. */
 f.slots[0][SRR1_SLOT_HEADER_SIZE+17]^=0x80;
 assert(srr1_load_manifest(&st,&hp,verify,&f,&active,&info)==0);
 puts("SRR1 C99 codec + streaming + durable dual-slot interruption tests PASS");return 0;
}
