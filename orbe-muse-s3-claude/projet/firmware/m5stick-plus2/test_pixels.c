#include <assert.h>
#include <stdio.h>
#include "avatar/muse_pixel.c"

int main(void)
{
    uint16_t strip[16][137];
    for (unsigned i=0; i<256; ++i) {
        muse_pose_t p = {.mode=(muse_mode_t)((i/16)%MUSE_MODE_COUNT),.t=.11f*i,
                         .level=(i%31)/30.f,.happy=(i%13)/12.f,.working=i%2};
        muse_pixel_set_background(i%7 ? 0 : 0x080c10);
        muse_pixel_set_size(128);
        muse_pixel_render(&p);
        for (int y=0; y<128; y+=16) {
            memset(strip,0x55,sizeof(strip));
            muse_pixel_scale(&strip[0][0],137,0,66,y,y+15);
            muse_pixel_scale(&strip[0][67],137,67,127,y,y+15);
            for (int row=0; row<16; row++) {
                for (int x=128; x<137; ++x) assert(strip[row][x]==0x5555);
                if (!((y+row)%2)) for (int x=0;x<64;x++)
                    assert(strip[row][x*2]==muse_pixel_cell_rgb565(x,(y+row)/2));
                assert(fwrite(strip[row],2,128,stdout)==128);
            }
        }
    }
    fprintf(stderr,"grid=%zu\n",sizeof grid);
    return 0;
}
