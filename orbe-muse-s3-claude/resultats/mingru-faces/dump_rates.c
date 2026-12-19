// Host run of the Orbe's SNN (avatar/cortex.h), same seeded inputs as bench.c; prints the 11 face rates per step.
#include <stdio.h>
#include <cortex.h>
static unsigned seed;
static float unit(void) { seed=1664525u*seed+1013904223u; return (seed>>8)*(1.f/16777216); }
int main(void) {
    const char *names[]={"smooth","muse_proxy","noise","repeat","switch"};
    for(int task=0;task<5;task++) for(int run=0;run<3;run++) {
        static Orb o; memset(&o,0,sizeof o);
        float prev[4]={0},table[8][4];
        seed=18341+run;
        for(int k=0;k<8;k++) for(int j=0;j<4;j++) table[k][j]=unit();
        for(int t=0;t<4096;t++) {
            float u[4]; int mode=t/40%4;
            for(int j=0;j<4;j++) {
                float smooth=.5f+.45f*sinf(t*.1f*(j+1)+run), noise=unit();
                float pose[]={mode==1 || mode==3 ? noise:.03f*noise,(t%73==0)?1:prev[1]*.83f,mode==2,(mode+2)/7.f};
                u[j]=task==0?smooth:task==1?pose[j]:task==2?noise:task==3?table[t%8][j]:((t/128)%2?noise:smooth);
                prev[j]=u[j];
            }
            orb_step(&o,u);
            printf("%s,%d,%d",names[task],run,t);
            for(int f=0;f<11;f++) printf(",%.6f",o.net[o.large].rates[f]);
            printf("\n");
        }
    }
    return 0;
}
