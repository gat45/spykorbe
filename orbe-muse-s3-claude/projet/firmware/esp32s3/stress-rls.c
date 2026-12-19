#include <assert.h>
#include <stdio.h>
#include "avatar/orb_memory.h"
static void check_p(const float *p) {
    double l[ORB_D][ORB_D]={0};
    for(int i=0;i<ORB_D;i++) for(int j=0;j<=i;j++) {
        double v=p[orb_idx(i,j)];
        assert(isfinite(v) && fabs(v)<=100.001);
        for(int k=0;k<j;k++) v-=l[i][k]*l[j][k];
        if(i==j) assert(v>0);
        l[i][j]=i==j?sqrt(v):v/l[j][j];
    }
}
int main(void) {
    Orb a={0};
    unsigned rng=1345;
    float peak=0;
    for(int t=0;t<270000;t++) {
        float u[4];
        for(unsigned j=0;j<4;j++) {
            rng=rng*1664525u+1013904223u;
            u[j]=t<100000?.2f:t<170000?(t&1):t<250000?(rng>>8)/16777216.f:0;
        }
        if(t==250000) orb_gap(&a);
        orb_step(&a,u);
        OrbNet *n=&a.net[a.large];
        if(t%500==0 || t==269999) check_p(n->covariance);
        for(int j=0;j<4;j++) {
            assert(isfinite(n->pred[j]));
            for(int i=0;i<ORB_D;i++) {
                float v=fabsf(n->w[j][i]);
                assert(v<=16);
                peak=fmaxf(v,peak);
            }
        }
    }
    OrbMemory m;
    assert(orb_pack(&m,&a) && orb_restore(&a,&m));
    printf("RLS stress OK steps=270000 peak=%g brain=%zu checkpoint=%zu\n",peak,sizeof a,sizeof m);
}
