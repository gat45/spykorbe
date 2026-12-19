// Same seeded inputs for archived and current headers. No lookahead.
#include <stdio.h>
#include <assert.h>
#include <cortex.h>
#ifdef REPORT
#include <stdlib.h>
#define FIRST_SEED (3*group)
#endif
#ifndef FIRST_SEED
#define FIRST_SEED 7201
#endif
#ifndef RUNS
#define RUNS 5
#endif
#ifndef POP
#define POP 0
#endif
static unsigned seed;
static float unit(void) {
    seed=1664525u*seed+1013904223u;
    return (seed>>8)*(1.f/16777216);
}
#ifdef REPORT
int main(int argc,char **argv) {
    assert(argc==2);
    int group=atoi(argv[1]);
    assert(group>=8 && group<=23);
#else
int main(void) {
#endif
    const char *names[]={"smooth","muse_proxy","noise","repeat","switch"};
    for(int task=0;task<5;task++) {
        double mse=0,persist=0,trend=0;
#ifdef REPORT
        double mae=0,worst=0;
        unsigned trials=0, eligible=0;
#endif
        unsigned count=0,grow=0,shrink=0,large=0;
        for(int run=0;run<RUNS;run++) {
            Orb o={.large=POP==200};
            float prev[4]={0},older[4]={0},table[8][4];
            seed=FIRST_SEED+run;
            for(int k=0;k<8;k++) for(int j=0;j<4;j++) table[k][j]=unit();
            for(int t=0;t<2048;t++) {
                float u[4];
                int mode=t/40%4;
                for(int j=0;j<4;j++) {
                    float smooth=.5f+.45f*sinf(t*.1f*(j+1)+run+(FIRST_SEED-7201)*.001f);
                    float noise=unit();
                    float pose[]={mode==1 || mode==3 ? noise:.03f*noise,
                                  (t%73==0)?1:prev[1]*.83f,mode==2,(mode+2)/7.f};
                    u[j]=task==0?smooth:task==1?pose[j]:task==2?noise:
                         task==3?table[t%8][j]:((t/128)%2?noise:smooth);
                    if(t>=64 && o.net[o.large].samples) {
                        float e=u[j]-o.net[o.large].pred[j];
                        float p=u[j]-prev[j],q=u[j]-orb_clip(2*prev[j]-older[j]);
#ifdef REPORT
                        mae+=fabs(e);
                        if(fabs(e)>worst) worst=fabs(e);
#endif
                        mse+=e*e; persist+=p*p; trend+=q*q; count++;
                    }
                    older[j]=prev[j]; prev[j]=u[j];
                }
                unsigned old=o.large;
#ifdef REPORT
                if(t>=64) eligible+=4;
                if(!POP && o.phase>=88) trials++;
#endif
                if(POP) {
                    assert(100+100*o.large==POP);
                    orb_run(&o,o.large,u);
                } else orb_step(&o,u);
#ifdef CHECK_TRIAL_HISTORY
                if(o.phase==89) {
                    assert(o.net[0].cursor==o.net[1].cursor);
                    assert(memcmp(o.net[0].history,o.net[1].history,sizeof(o.net[0].history))==0);
                }
#endif
                grow+=o.large>old; shrink+=o.large<old;
                assert((o.pulse==8)==(o.large>old));
                large+=o.large;
            }
        }
#ifdef REPORT
        assert(POP==0 ? trials>0 : trials==0);
        printf("%s,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%u,%u\n",names[task],FIRST_SEED,
               ORB_RLS38,POP,mse/count,mae/count,worst,mse/persist,(double)count/eligible,large,trials);
#else
        printf("%s mse=%.8f persist=%.8f trend=%.8f grow=%u shrink=%u frames200=%u\n",
               names[task],mse/count,persist/count,trend/count,grow,shrink,large);
#endif
    }
}
