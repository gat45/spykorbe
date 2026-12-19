#include <assert.h>
#include <stdio.h>
#include "avatar/muse_pixel.c"
#include "graphics.h"

int main(void) {
    unsigned grow=0, shrink=0, bits=0, hits=0;
    unsigned rng=7201;
    for(int t=0;t<4096;t++) {
        float u[4];
        for(int j=0;j<4;j++) u[j]=.5f+.45f*sinf(t*.1f*(j+1));
        if(t==2048) orb_gap(&brain);
        if(t>=2048) {
            int mode=t/40%4;
            rng=1664525u*rng+1013904223u;
            u[0]=(rng>>8)*(1.f/16777216)*(mode%2?1:.03f);
            u[1]=(t%73==0);
            u[2]=(mode==2);
            u[3]=(mode+2)/7.f;
        }
        unsigned old=brain.large;
        orb_step(&brain,u);
        grow+=brain.large>old;
        shrink+=brain.large<old;
        assert((brain.pulse==8)==(brain.large>old));
        OrbNet *net=&brain.net[brain.large];
        for(int i=0;i<11;i++) {
            assert(net->rates[i]>=0 && net->rates[i]<=1);
            hits+=net->rates[i]>0;
        }
        for(unsigned i=0;i<100+100*brain.large;i++) bits|=1u<<brain.cells[100*brain.large+i].precision;
        for(int j=0;j<4;j++) assert(net->pred[j]>=0 && net->pred[j]<=1);
    }
    printf("brain=%zu growth=%u decrease=%u precision_mask=%u hits=%u\n",sizeof(brain),grow,shrink,bits,hits);
    assert(grow && shrink && hits && bits==15);
    OrbNet *active=&brain.net[brain.large];
    float retained[4][16];
    memcpy(retained,active->w,sizeof(retained));
    orb_gap(&brain);
    assert(!active->length && !active->samples && !brain.pulse);
    float first[]={.1f,.2f,.3f,.4f};
    orb_step(&brain,first);
    assert(!memcmp(retained,active->w,sizeof(retained)) && active->loss==0);
    muse_pixel_set_size(410);
    muse_pose_t awake={.mode=MUSE_MODE_IDLE,.t=1};
    muse_pixel_render(&awake);
    graphics_check();
    muse_pixel_set_background(0x445566);
    muse_pixel_render(&awake);
    assert(muse_pixel_cell_rgb565(0,0)==rgb565(0x445566,1));
    muse_pixel_set_background(0);
    view.pulse=1;
    muse_pixel_render(&awake);
    assert(grid[180*192+96]!=0);
    for(int y=61;y<64;y++) for(int x=0;x<64;x++) assert(!muse_pixel_cell_rgb565(x,y));
    muse_pixel_set_size(410);
    for(int mode=0;mode<MUSE_MODE_COUNT;mode++) {
        muse_pose_t p={.mode=(muse_mode_t)mode,.t=(float)mode,.level=.6f};
        muse_pixel_render(&p);
        int lit=0;
        for(int y=0;y<410;y++) {
            uint16_t row[401]={0};
            muse_pixel_scale(row,401,10,409,y,y);
            assert(!row[400]);
            for(int x=10;x<410;x++) {
                assert(row[x-10]==grid[(y*192/410)*192+x*192/410]);
                lit+=!!row[x-10];
            }
        }
        assert((lit==0)==(mode==MUSE_MODE_OFF));
    }
    memset(&brain,0,sizeof brain);
    float travel=0;
    for(int t=0;t<500;t++) {
        float prior=angle;
        awake.t=10+t*.12f;
        muse_pixel_render(&awake);
        float step=angle-prior;
        if(t>=400) travel+=step<0 ? step+6.283185f : step;
        assert(!view.pulse || view.n==200);
    }
    printf("idle radians per 12s=%f\n",travel);
    assert(travel>1.f);
    return 0;
}
