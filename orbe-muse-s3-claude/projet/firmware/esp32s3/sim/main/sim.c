#include "cortex.h"
#include <stdio.h>
#include <assert.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_psram.h"
#include "esp_memory_utils.h"
#ifdef SIM_MUSE
#include "muse_pixel.c"
#include "../../graphics.h"
#endif
static Orb state;
void app_main(void) {
    unsigned grow=0, shrink=0, mask=0;
    float mse=0;
    for(int t=0;t<512;t++) {
        float u[4];
        for(int j=0;j<4;j++) {
            u[j]=.5f+.45f*sinf(t*.1f*(j+1));
            float e=u[j]-state.net[state.large].pred[j];
            if(t>=64) mse+=e*e;
        }
        unsigned old=state.large;
        orb_step(&state,u);
        grow+=state.large>old;
        shrink+=state.large<old;
        assert((state.pulse==8)==(state.large>old));
        for(unsigned i=0;i<100+100*state.large;i++)
            mask|=1u<<state.cells[100*state.large+i].precision;
        if(t%16==0) vTaskDelay(1);
    }
    assert(isfinite(mse) && mask==15);
    OrbNet *net=&state.net[state.large];
    static float saved[4][16];
    memcpy(saved,net->w,sizeof(saved));
    orb_gap(&state);
    assert(!net->length && !net->samples && !state.pulse);
    float u[]={0,1,0,1};
    orb_step(&state,u);
    assert(!memcmp(saved,net->w,sizeof(saved)) && net->loss==0);
    for(int t=0;t<128;t++) {
        u[0]=(float)((t*5)%8)/8;
        orb_step(&state,u);
        // A trial can change the active population during this sequence.
        // Verify all eight successors in the last period, including wraparound.
        if(t>=120) {
            float next=(float)(((t+1)*5)%8)/8;
            assert(fabsf(state.net[state.large].pred[0]-next)<.01f);
        }
    }
#ifdef SIM_MUSE
#if CONFIG_SPIRAM_MODE_OCT
    assert(esp_psram_is_initialized() && esp_psram_get_size()==8388608);
    assert(esp_ptr_external_ram(&brain) && esp_ptr_external_ram(grid));
    printf("ORB_OCTAL_PASS cortex=external grid=external bytes=%u\n",(unsigned)esp_psram_get_size());
#endif
    muse_pose_t pose={.mode=MUSE_MODE_LISTENING,.level=.7f};
    muse_pixel_render(&pose);
    vTaskDelay(pdMS_TO_TICKS(160));
    pose.t=.16f;
    muse_pixel_render(&pose);
    assert(view.n==100);
    graphics_check();
    vTaskDelay(pdMS_TO_TICKS(650));
    pose.t=1;
    muse_pixel_render(&pose);
    vTaskDelay(pdMS_TO_TICKS(150));
    assert(brain.phase==1);
    printf("ORB_UI_PASS task=1 resume=1\n");
#endif
    printf("ORB_SIM_PASS size=%u mse=%.7f grow=%u shrink=%u mask=%u\n",
           (unsigned)sizeof(state),mse/(448*4),grow,shrink,mask);
    fflush(stdout);
}
