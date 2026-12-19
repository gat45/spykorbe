#pragma once
#include <math.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>

// The target is the maximum additional demand over the next second.
// For memory this is the drop to the smallest amount still available.
// Supervision is delayed, with the candidate frozen at issue time.
enum { WM_RAM, WM_DMA_BLOCK, WM_PSRAM, WM_PS_BLOCK, WM_COMPUTE, WM_DIMS };
enum { WM_BOOT, WM_IDLE, WM_LISTEN, WM_THINK, WM_SPEAK, WM_ERROR, WM_OFF,
       WM_SCAN, WM_TRANSFER, WM_CALL_LISTEN, WM_CALL_THINK, WM_CALL_SPEAK,
       WM_CALL_OTHER, WM_PHASES };
enum { WM_HORIZON_MS = 1000, WM_GAP_MS = 500, WM_HISTORY = 16, WM_WARMUP = 8 };

typedef struct {
    float demand[WM_DIMS], advantage[WM_DIMS];
    uint16_t transitions[WM_PHASES];
    uint16_t count;
} WorldRow;

typedef struct {
    uint32_t version;
    WorldRow rows[WM_PHASES];
    uint32_t checksum;
} WorldMemory;

typedef struct {
    uint32_t ms, value[WM_DIMS];
    unsigned phase;
} WorldSample;

typedef struct {
    WorldSample from;
    float candidate[WM_DIMS];
    uint32_t worst[WM_DIMS];
    unsigned used, next;
} WorldPending;

typedef struct {
    WorldMemory memory;
    WorldPending pending[WM_HISTORY];
    unsigned head, size, scored, hits, baseline_hits, gaps;
    uint32_t last_ms;
    float model_abs[WM_DIMS], baseline_abs[WM_DIMS];
} OrbWorld;

typedef struct {
    uint32_t expected[WM_DIMS];
    unsigned next, used, support, votes;
} WorldPrediction;

static inline uint32_t world_checksum(const WorldMemory *m) {
    const unsigned char *p=(const unsigned char *)m;
    uint32_t h=2166136261u;
    for(size_t i=0;i<offsetof(WorldMemory,checksum);i++) h=(h^p[i])*16777619u;
    return h;
}

#define WORLD_SCHEMA 0x574d0101u
static inline int world_valid(const WorldMemory *m) {
    if(m->version!=WORLD_SCHEMA || m->checksum!=world_checksum(m)) return 0;
    for(unsigned i=0;i<WM_PHASES;i++){
        const WorldRow *r=&m->rows[i];
        unsigned count=0;
        for(unsigned j=0;j<WM_PHASES;j++) count+=r->transitions[j];
        if(count!=r->count || count>4096) return 0;
        for(unsigned j=0;j<WM_DIMS;j++)
            if(!isfinite(r->demand[j]) || r->demand[j]<0 || r->demand[j]>16777216.f ||
               !isfinite(r->advantage[j]) || fabsf(r->advantage[j])>16777216.f) return 0;
    }
    return 1;
}

static inline void world_learn(OrbWorld *w,const WorldPending *p,unsigned to) {
    WorldRow *r=&w->memory.rows[p->from.phase];
    if(r->count>=4096){
        r->count=0;
        for(unsigned i=0;i<WM_PHASES;i++){
            r->transitions[i]/=2;
            r->count+=r->transitions[i];
        }
    }
    r->transitions[to]++;
    r->count++;
    w->scored++;
    w->hits+=p->next==to;
    w->baseline_hits+=p->from.phase==to;
    float eta=1.f/(float)(r->count<32 ? r->count : 32);
    for(unsigned j=0;j<WM_DIMS;j++){
        float actual=(float)p->worst[j];
        float err=fabsf(actual-p->candidate[j]);
        w->model_abs[j]+=(p->used&(1u<<j)) ? err : actual;
        w->baseline_abs[j]+=actual;
        r->advantage[j]+=eta*(actual-err-r->advantage[j]);
        r->demand[j]+=eta*(actual-r->demand[j]);
    }
}

static inline WorldPrediction world_step(OrbWorld *w,const WorldSample *s) {
    WorldPrediction result={0};
    if(s->phase>=WM_PHASES) return result;
    if(w->size && s->ms-w->last_ms>WM_GAP_MS) {
        w->head=w->size=0; // no learning across sleep or missing telemetry
        w->gaps++;
    }
    w->last_ms=s->ms;
    for(unsigned i=0;i<w->size;i++){
        WorldPending *p=&w->pending[(w->head+i)%WM_HISTORY];
        for(unsigned j=0;j<WM_DIMS;j++){
            uint32_t a=p->from.value[j], b=s->value[j];
            uint32_t d=j==WM_COMPUTE ? (b>a ? b-a : 0) : (a>b ? a-b : 0);
            if(d>p->worst[j]) p->worst[j]=d;
        }
    }
    while(w->size && s->ms-w->pending[w->head].from.ms>=WM_HORIZON_MS){
        world_learn(w,&w->pending[w->head],s->phase);
        w->head=(w->head+1)%WM_HISTORY;
        w->size--;
    }
    const WorldRow *r=&w->memory.rows[s->phase];
    result.next=s->phase;
    result.support=r->count;
    if(r->count>=WM_WARMUP){
        for(unsigned i=0;i<WM_PHASES;i++)
            if(r->transitions[i]>r->transitions[result.next]) result.next=i;
    }
    result.votes=r->transitions[result.next];
    for(unsigned j=0;j<WM_DIMS;j++){
        uint32_t v=s->value[j];
        if(r->count>=WM_WARMUP && r->advantage[j]>0){
            uint32_t d=(uint32_t)(r->demand[j]+.5f);
            result.used|=1u<<j;
            v=j==WM_COMPUTE ? v+d : (d<v ? v-d : 0);
        }
        result.expected[j]=v;
    }
    if(w->size<WM_HISTORY){
        WorldPending *p=&w->pending[(w->head+w->size++)%WM_HISTORY];
        p->from=*s;
        p->used=result.used;
        p->next=result.next;
        memcpy(p->candidate,r->demand,sizeof(p->candidate));
        memset(p->worst,0,sizeof(p->worst));
    }
    return result;
}

// Never block Muse. Only optional Orbe maintenance may be postponed.
static inline int world_defer(unsigned now,const WorldPrediction *p) {
    if(now!=WM_IDLE) return 1;
    // A predicted busy phase or a contiguous block too small for even the
    // checkpoint is a reason to wait. Never start, cancel or mute a call.
    if(p->expected[WM_DMA_BLOCK]<sizeof(WorldMemory) ||
       p->expected[WM_PS_BLOCK]<sizeof(WorldMemory)) return 1;
    return p->support>=WM_WARMUP && p->next!=WM_IDLE && p->votes*2>p->support;
}
