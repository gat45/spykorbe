#pragma once
// Test-only. Mimic the clipped RGB565 strips requested by muse_dec_get_area.
static void graphics_check(void) {
    static uint16_t strip[16*525];
    const int sizes[]={1,47,64,127,192,218,256,320,384,410,502,512,519};
    unsigned checked=0;
    for(unsigned s=0;s<sizeof(sizes)/sizeof(*sizes);s++) {
        int n=sizes[s];
        muse_pixel_set_size(n);
        for(int pass=0;pass<3;pass++) {
            int left=pass==0?0:pass==1?n/7:n-1;
            int right=pass==1?n*5/6:n-1;
            int width=right-left+1,stride=width+3;
            for(int y=pass==1?3:0;y<n;y+=16) {
                int end=y+15<n?y+15:n-1;
                for(int r=0;r<=end-y;r++) strip[r*stride+width]=0x1234;
                muse_pixel_scale(strip,stride,left,right,y,end);
                for(int r=0;r<=end-y;r++) {
                    assert(strip[r*stride+width]==0x1234);
                    for(int x=left;x<=right;x++) {
                        assert(strip[r*stride+x-left]==grid[((y+r)*192/n)*192+x*192/n]);
                        checked++;
                    }
                }
            }
        }
#ifdef ESP_PLATFORM
        vTaskDelay(1);
#endif
    }
    printf("ORB_GRAPHICS_PASS pixels=%u\n",checked);
}
