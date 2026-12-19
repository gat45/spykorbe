#include "ngram_lookup.h"
static uint32_t read32(const uint8_t *p){
 return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);
}
int orbe_ngram_lookup(const uint8_t *table,size_t count,const uint16_t *history,size_t len,uint16_t *token,uint8_t *confidence){
 if(!table||!history||!token||!confidence||count>SIZE_MAX/8)return -1;
 size_t max=len<3?len:3;
 for(size_t n=1;n<=max;n++)if(history[len-n]>=1024)return -1;
 for(size_t n=max;n>0;n--){
  uint32_t key=(uint32_t)n<<30;
  for(size_t j=0;j<n;j++)key|=(uint32_t)history[len-n+j]<<(10*j);
  size_t l=0,r=count;
  while(l<r){size_t m=l+(r-l)/2;if(read32(table+8*m)<key)l=m+1;else r=m;}
  if(l<count&&read32(table+8*l)==key){
   const uint8_t *p=table+8*l;uint16_t t=(uint16_t)(p[4]|((uint16_t)p[5]<<8));
   if(t>=1024)return -1;
   *token=t;*confidence=p[6];return 1;
  }
 }
 return 0;
}
