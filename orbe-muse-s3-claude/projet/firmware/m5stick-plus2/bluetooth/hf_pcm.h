#pragma once
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>

// One producer and one consumer per direction. PCM is stored at 16 kHz.
enum { HF_SAMPLES=1600 };
typedef struct {
    int16_t *pcm;
    atomic_uint w, r, lost, shortfall;
} HfQueue;

static inline unsigned hf_space(HfQueue *q)
{
    unsigned w=atomic_load(&q->w), r=atomic_load(&q->r);
    return HF_SAMPLES-(w+2*HF_SAMPLES-r)%(2*HF_SAMPLES);
}

static inline void hf_push(HfQueue *q,const void *src,unsigned n,unsigned repeat,int gain)
{
    const uint8_t *bytes=src;
    unsigned w=atomic_load(&q->w);
    unsigned space=hf_space(q)/repeat;
    if(n>space) { atomic_fetch_add(&q->lost,n-space); n=space; }
    for(unsigned i=0;i<n;i++) {
        int16_t v;
        memcpy(&v,bytes+2*i,2);
        for(unsigned j=0;j<repeat;j++) {
            q->pcm[w%HF_SAMPLES]=(int32_t)v*gain/100;
            w=(w+1)%(HF_SAMPLES*2);
        }
    }
    atomic_store(&q->w,w);
}

static inline unsigned hf_pop(HfQueue *q,void *dst,unsigned n,unsigned decimate)
{
    uint8_t *bytes=dst;
    unsigned r=atomic_load(&q->r);
    unsigned available=(HF_SAMPLES-hf_space(q))/decimate;
    unsigned count=available<n?available:n;
    for(unsigned i=0;i<count;i++) {
        int32_t sum=0;
        for(unsigned j=0;j<decimate;j++) {
            sum+=q->pcm[r%HF_SAMPLES];
            r=(r+1)%(HF_SAMPLES*2);
        }
        int16_t v=sum/(int)decimate;
        memcpy(bytes+2*i,&v,2);
    }
    atomic_store(&q->r,r);
    if(count<n) {
        memset(bytes+count*2,0,(n-count)*2);
        atomic_fetch_add(&q->shortfall,n-count);
    }
    return count;
}
