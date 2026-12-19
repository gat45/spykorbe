#include <assert.h>
#include <stdio.h>
#include <time.h>
#include "avatar/muse_pixel.c"
static uint16_t strip[16*410];
static volatile unsigned digest;
static void reference(uint16_t *dst,int n,int y0,int y1) {
    for(int y=y0;y<=y1;y++,dst+=n) {
        int row=y*192/n,col=0,rem=0;
        for(int x=0;x<n;x++) {
            dst[x]=grid[row*192+col];
            rem+=192;
            while(rem>=n) { rem-=n; col++; }
        }
    }
}
int main(void) {
    for(int i=0;i<192*192;i++) grid[i]=(uint16_t)(i*13);
    const int sizes[]={192,320,410};
    for(int k=0;k<3;k++) {
        int n=sizes[k];
        muse_pixel_set_size(n);
        unsigned hashes[2];
        for(int version=0;version<2;version++) {
            clock_t start=clock();
            digest=0;
            for(int t=0;t<500;t++) for(int y=0;y<n;y+=16) {
                int end=y+15<n?y+15:n-1;
                if(version) muse_pixel_scale(strip,n,0,n-1,y,end);
                else reference(strip,n,y,end);
                digest+=strip[(y+t)%n];
            }
            hashes[version]=digest;
            printf("width=%d %s cpu_ms=%.2f digest=%u\n",n,version?"cached":"reference",
                   (double)(clock()-start)*1000/CLOCKS_PER_SEC,digest);
        }
        assert(hashes[0]==hashes[1]);
    }
}
