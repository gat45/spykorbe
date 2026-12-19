// Capture the host renderer at the first measured growth. No forced pulse.
#include <png.h>
#include <stdio.h>
#include "avatar/muse_pixel.c"
static int capture(void) {
    enum { W=192 };
    static uint16_t frame[W*W];
    static unsigned char pixels[W*W*3];
    muse_pixel_set_size(W);
    muse_pixel_scale(frame,W,0,W-1,0,W-1);
    for(int i=0;i<W*W;i++) {
        unsigned c=frame[i];
        pixels[3*i]=(c>>11)*255/31;
        pixels[3*i+1]=((c>>5)&63)*255/63;
        pixels[3*i+2]=(c&31)*255/31;
    }
    png_image out={.version=PNG_IMAGE_VERSION,.width=W,.height=W,.format=PNG_FORMAT_RGB};
    return png_image_write_to_file(&out,"orbe-pulse.png",0,pixels,0,NULL);
}
int main(void) {
    unsigned rng=7201;
    muse_pose_t p={0};
    for(int t=0;t<4096;t++) {
        int phase=(t/40)%4;
        rng=1664525u*rng+1013904223u;
        p.t=t*.1f;
        p.mode=(muse_mode_t)(MUSE_MODE_IDLE+phase);
        p.level=(rng>>8)*(1.f/16777216)*(phase%2?1:.03f);
        p.happy=t%73==0;
        p.working=phase==2;
        muse_pixel_render(&p);
        if(view.pulse==3) {
            printf("frame=%d neurons=%u pulse=%u\n",t,view.n,view.pulse);
            return !capture();
        }
    }
    return 1;
}
