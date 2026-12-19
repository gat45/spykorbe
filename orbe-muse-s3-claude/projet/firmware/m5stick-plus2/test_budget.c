#include <assert.h>
#include <stdio.h>
#include "orb_budget.h"

int main(void)
{
    const float u[4] = {.1f,.2f,.3f,.4f};
    unsigned normal=0, limited=0;
    for(unsigned n=0;n<2;++n) {
        for(unsigned trial=0;trial<128;trial++) {
            Orb o={.large=n,.phase=trial,.pulse=4};
            OrbBudget b={0};
            o.net[n].w[0][0]=.375f;
            o.net[1-n].w[0][0]=.875f;
            o.cells[275].precision=3;
            uint32_t t=UINT32_MAX-900;
            for(unsigned k=0;k<256;k++,t+=100) {
                unsigned char frozen[sizeof(OrbCell)*200];
                memcpy(frozen,&o.cells[100],sizeof frozen);
                orb_budget_step(&b,&o,u,t,true);
                assert(b.limited && !o.large && !o.pulse && o.phase==1);
                assert(!memcmp(frozen,&o.cells[100],sizeof frozen));
                if(!k) assert(o.net[0].w[0][0]==.375f);
                if(!trial && !n && k<128) {
                    normal+=100+(k>=88?200:0);
                    limited+=100;
                }
            }
            assert(o.net[0].length==16);
            for(unsigned k=1;k<10;++k,t+=100) {
                orb_budget_step(&b,&o,u,t,false);
                assert(b.limited && !o.large);
            }
            Orb copy=o;
            orb_select(&copy,n);
            orb_step(&copy,u);
            orb_budget_step(&b,&o,u,t,false);
            assert(!b.limited && o.large==n && !o.pulse && o.phase==1);
            assert(!memcmp(copy.net[n].w,o.net[n].w,sizeof(o.net[n].w)));
        }
    }
    WorldPrediction p={.next=WM_SPEAK,.support=WM_WARMUP,.votes=WM_WARMUP/2};
    assert(!orb_anticipates_audio(&p));
    p.votes++;
    assert(orb_anticipates_audio(&p));
    p.next=WM_IDLE;
    assert(!orb_anticipates_audio(&p));
    assert(normal==20800 && limited==12800);
    printf("Budget OK, 256 transitions, updates %u -> %u per 128 steps\n",normal*5,limited*5);
}
