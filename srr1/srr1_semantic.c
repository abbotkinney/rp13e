#include "srr1_semantic.h"
#include <string.h>
#define BUNDLE_MAGIC 0x53524231u
static uint16_t u16(const uint8_t*p){return(uint16_t)(((uint16_t)p[0]<<8)|p[1]);}
static uint32_t u32(const uint8_t*p){return((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
int srr1_semantic_load(srr1_bundle_read_fn rd,void*ctx,size_t length,srr1_semantic_registry_t*out){
 uint8_t h[SRR1_BUNDLE_HEADER_SIZE],r[SRR1_BUNDLE_RECORD_SIZE];size_t i;uint16_t count;
 if(!rd||!out||length<sizeof(h)||rd(0,h,sizeof(h),ctx))return -1;
 if(u32(h)!=BUNDLE_MAGIC||h[4]!=1||h[5]!=0||h[10]||h[11]||h[12]||h[13]||h[14]||h[15])return -2;
 count=u16(h+6);if(count>SRR1_SEMANTIC_MAX_DEFINITIONS||u32(h+8)!=length||length!=sizeof(h)+(size_t)count*SRR1_BUNDLE_RECORD_SIZE)return -3;
 memset(out,0,sizeof(*out));out->definition_count=count;
 for(i=0;i<count;i++){srr1_definition_t*d=&out->definitions[i];size_t j;
  if(rd(sizeof(h)+i*sizeof(r),r,sizeof(r),ctx))return -4;
  d->id=u16(r);d->kind=r[2];d->flags=r[3];d->a=u16(r+4);d->b=u16(r+6);d->c=u16(r+8);d->d=u16(r+10);
  if(!d->id||d->kind<SRR1_KIND_SENSOR||d->kind>SRR1_KIND_HANDLER)return -5;
  for(j=0;j<i;j++)if(out->definitions[j].id==d->id)return -6;
  if(d->kind==SRR1_KIND_TRANSITION){srr1_transition_index_t*x=&out->transitions[out->transition_count++];if(!d->a||!d->b)return -7;x->state=d->a;x->event=d->b;x->definition_id=d->id;}
  if(d->kind==SRR1_KIND_HANDLER){srr1_handler_index_t*x=&out->handlers[out->handler_count++];if(!d->a||!d->b||!d->c)return -8;x->action=d->a;x->capability=d->b;x->definition_id=d->id;}
 }
 return 1;
}
const srr1_definition_t*srr1_semantic_get(const srr1_semantic_registry_t*r,uint16_t id){size_t i;if(!r||!id)return NULL;for(i=0;i<r->definition_count;i++)if(r->definitions[i].id==id)return &r->definitions[i];return NULL;}
const srr1_transition_index_t*srr1_semantic_transition(const srr1_semantic_registry_t*r,uint16_t state,uint16_t event){size_t i;if(!r)return NULL;for(i=0;i<r->transition_count;i++)if(r->transitions[i].state==state&&r->transitions[i].event==event)return &r->transitions[i];return NULL;}
const srr1_handler_index_t*srr1_semantic_handler(const srr1_semantic_registry_t*r,uint16_t action,uint16_t capability){size_t i;if(!r)return NULL;for(i=0;i<r->handler_count;i++)if(r->handlers[i].action==action&&r->handlers[i].capability==capability)return &r->handlers[i];return NULL;}
