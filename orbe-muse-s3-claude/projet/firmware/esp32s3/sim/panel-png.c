// Decode only the simulated CO5300 framebuffer, in RGB565 wire order.
#include <png.h>
#include <stdio.h>
int main(void) {
    static unsigned char pixels[410*502*3];
    for(int i=0;i<410*502;i++) {
        int a=getchar(),b=getchar();
        if(a<0 || b<0) return 1;
        unsigned c=(a<<8)|b;
        pixels[3*i]=(c>>11)*255/31;
        pixels[3*i+1]=((c>>5)&63)*255/63;
        pixels[3*i+2]=(c&31)*255/31;
    }
    png_image out={.version=PNG_IMAGE_VERSION,.width=410,.height=502,.format=PNG_FORMAT_RGB};
    return !png_image_write_to_file(&out,"panel.png",0,pixels,0,NULL);
}
