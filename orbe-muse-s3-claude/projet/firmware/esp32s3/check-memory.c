#include <assert.h>
#include <stdio.h>
#include "avatar/orb_memory.h"
#include "avatar/forecast.h"
int main(void) {
    for(unsigned n=100;n<=200;n+=100) {
        unsigned kept=0,total=0;
        float old=0,new_error=0;
        for(unsigned k=0;k<orb_offset[n];k++) if(orb_source[k]<n) {
            float ref=orb_weight(800+k,3), q=orb_weight(800+k,0);
            total++; kept+=q!=0;
            assert(q*ref>=0);
            old+=ref*ref;
            new_error+=(q-ref)*(q-ref);
        }
        assert(kept && new_error<old);
        printf("INT2 n=%u kept=%u/%u residual=%g\n",n,kept,total,new_error/old);
    }
    OrbForecast f={0};
    float pose[4]={0},rates[11]={0};
    for(int i=0;i<128;i++) {
        float device[]={i%2?.2f:.4f,.1f,.3f};
        forecast_step(&f,pose,rates,device);
    }
    assert(f.samples==127 && f.loss[0]<f.hold[0] && f.loss[1]==0);
    f.ready=0;
    float fresh[]={.8f,.3f,.6f};
    forecast_step(&f,pose,rates,fresh);
    assert(f.samples==127);
    printf("forecast bytes=%zu\n",sizeof f);
    Orb a={0}, b={0};
    OrbMemory m;
    for(int i=0;i<512;i++){
        float u[]={.5f+.45f*sinf(i*.1f),i%9==0,.2f,.4f};
        orb_step(&a,u);
        unsigned hits=0;
        for(unsigned j=0;j<25;j++) hits+=__builtin_popcount(a.fired[a.large][j]);
        assert(hits<=100+100*a.large);
    }
    orb_pack(&m,&a);
    assert(orb_restore(&b,&m));
    assert(!memcmp(a.net[a.large].w,b.net[b.large].w,sizeof(m.w)));
    assert(!b.pulse && !b.net[b.large].length);
    OrbMemory prior=m;
    float invalid[]={NAN,INFINITY,-INFINITY,1001.f,-1001.f};
    for(unsigned i=0;i<5;i++){
        b.net[b.large].w[3][15]=invalid[i];
        assert(!orb_pack(&m,&b) && !memcmp(&prior,&m,sizeof m));
        assert(orb_restore(&b,&prior));
        if(i>=3) continue;
        assert(orb_clip(invalid[i])==0);
        for(unsigned j=0;j<4;j++){
            float input[]={.1f,.2f,.3f,.4f};
            input[j]=invalid[i];
            orb_step(&b,input);
            assert(!b.phase && !b.net[b.large].samples);
            orb_step(&b,pose);
            assert(b.phase==1 && orb_pack(&m,&b) && !memcmp(&prior,&m,sizeof m));
        }
    }
    m.checksum++;
    assert(!orb_restore(&b,&m));
    m.w[1][1]=NAN;
    m.checksum=orb_checksum(&m);
    assert(!orb_restore(&b,&m));
    m.large=2;
    m.checksum=orb_checksum(&m);
    assert(!orb_restore(&b,&m));
    printf("memory=%zu brain=%zu OK\n",sizeof(m),sizeof(a));
}
