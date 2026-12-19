#include "orb_world.h"
#include <assert.h>
#include <stdio.h>

// An intentionally repeatable synthetic trace. Not a measurement of the M5.
static WorldSample sample(uint32_t t, unsigned phase) {
    WorldSample s={t,{52000,40000,300000,180000,5000},phase};
    return s;
}

int main(void) {
    OrbWorld w={0};
    WorldSample a=sample(0,WM_IDLE);
    WorldPrediction p=world_step(&w,&a);
    assert(!p.used && p.next==WM_IDLE && !world_defer(WM_IDLE,&p));
    assert(world_defer(WM_CALL_LISTEN,&p));
    for(unsigned i=1;i<10;i++){
        a.ms=100*i;
        world_step(&w,&a);
    }
    assert(!w.scored);
    a.ms=1000;
    world_step(&w,&a);
    assert(w.scored==1 && w.memory.rows[WM_IDLE].count==1);
    a.ms=2000;
    world_step(&w,&a);
    assert(w.scored==1 && w.gaps==1);
    // Each episode starts from idle; activity arrives only after the forecast.
    for(unsigned i=0;i<80;i++){
        uint32_t t=5000+i*3000;
        a=sample(t,WM_IDLE);
        p=world_step(&w,&a);
        if(i>48){
            assert(p.next==WM_CALL_LISTEN && world_defer(WM_IDLE,&p));
            assert(p.used==31 && p.expected[WM_DMA_BLOCK]<26000);
            assert(p.expected[WM_COMPUTE]>11800);
        }
        for(unsigned j=1;j<=10;j++){
            a=sample(t+100*j,WM_CALL_LISTEN);
            if(j==6){
                a.value[WM_RAM]-=12000;
                a.value[WM_DMA_BLOCK]-=16000;
                a.value[WM_PSRAM]-=60000;
                a.value[WM_PS_BLOCK]-=30000;
                a.value[WM_COMPUTE]+=8000;
            }
            world_step(&w,&a);
        }
    }
    for(unsigned j=0;j<WM_DIMS;j++) assert(w.model_abs[j]<w.baseline_abs[j]);
    assert(w.hits>w.baseline_hits);
    printf("synthetic: hits %u/%u hold %u RAM MAE %.0f hold %.0f object %zu checkpoint %zu\n",
           w.hits,w.scored,w.baseline_hits,w.model_abs[0]/w.scored,
           w.baseline_abs[0]/w.scored,sizeof(w),sizeof(w.memory));
    w.memory.version=WORLD_SCHEMA;
    w.memory.checksum=world_checksum(&w.memory);
    assert(world_valid(&w.memory));
    w.memory.rows[0].count++;
    assert(!world_valid(&w.memory));
    w.memory.checksum=world_checksum(&w.memory);
    assert(!world_valid(&w.memory));
    memset(&w,0,sizeof(w));
    // Millisecond wrap and ageing, followed by a constant idle baseline.
    for(unsigned i=0;i<6000;i++){
        a=sample(UINT32_MAX-900u+i*100u,WM_IDLE);
        p=world_step(&w,&a);
    }
    assert(!w.gaps && w.scored==5990 && !p.used && !world_defer(WM_IDLE,&p));
    w.memory.version=WORLD_SCHEMA;
    w.memory.checksum=world_checksum(&w.memory);
    assert(world_valid(&w.memory));
    assert(sizeof(w)<=2560);
    puts("world tests OK");
}
