// The worker owns the cortex. The UI reads only complete snapshots.
#include "muse_pixel.h"
#include "cortex.h"

#ifdef ESP_PLATFORM
#include "esp_attr.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "orb_memory.h"
#if CONFIG_SPIRAM_ALLOW_BSS_SEG_EXTERNAL_MEMORY
#define ORB_RAM EXT_RAM_BSS_ATTR
#endif
#endif
#ifndef ORB_RAM
#define ORB_RAM
#endif
static ORB_RAM Orb brain;
#ifdef CONFIG_MUSE_BOARD_M5STACK_STICKC_PLUS2
#include "forecast.h"
static ORB_RAM OrbForecast forecast;
static void observe_device(const float pose[4],const float rates[11],unsigned us) {
    float now[]={orb_clip(us/100000.f),
        orb_clip(heap_caps_get_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT)/524288.f),
        orb_clip(heap_caps_get_free_size(MALLOC_CAP_SPIRAM)/2097152.f)};
    forecast_step(&forecast,pose,rates,now);
    if(forecast.samples==128) {
        ESP_LOGI("spykorbe","next_us=%u next_ram=%u next_psram=%u",
            (unsigned)(forecast.next[0]*100000),(unsigned)(forecast.next[1]*524288),
            (unsigned)(forecast.next[2]*2097152));
        for(int j=0;j<3;j++) {
            ESP_LOGI("spykorbe","channel=%d mse_e12=%llu hold_e12=%llu",j,
                (unsigned long long)(forecast.loss[j]*1e12f/128),
                (unsigned long long)(forecast.hold[j]*1e12f/128));
            forecast.loss[j]=forecast.hold[j]=0;
        }
        forecast.samples=0;
    }
}
#endif
typedef struct {
    float rates[11], potential;
    uint8_t active[200], charge[200];
    unsigned n, pulse;
} OrbView;
static OrbView view;
static void snapshot(OrbView *out) {
    const OrbNet *net=&brain.net[brain.large];
    memcpy(out->rates,net->rates,sizeof(out->rates));
    out->n=100+100*brain.large;
    out->pulse=brain.pulse;
    const OrbCell *cell=brain.cells+100*brain.large;
    out->potential=0;
    for(unsigned i=0;i<out->n;i++) {
        out->potential+=orb_clip(fabsf(cell[i].v)/(1+cell[i].a))/out->n;
        out->active[i]=(brain.fired[brain.large][i>>3]&(1u<<(i&7))) || cell[i].refractory;
        out->charge[i]=(uint8_t)(255*orb_clip(cell[i].v/(1+cell[i].a)));
    }
}
#ifdef ESP_PLATFORM
typedef struct { float u[4]; TickType_t at; } OrbInput;
static QueueHandle_t inputs, frames;
static void orb_worker(void *arg) {
    (void)arg;
    OrbInput in;
    OrbView out={0};
    unsigned peak=0;
    TickType_t last_at=0;
    int seen=0;
#ifdef CONFIG_MUSE_BOARD_M5STACK_STICKC_PLUS2
    orb_load(&brain);
    int64_t next_save=esp_timer_get_time()+30000000LL;
    unsigned learned=0;
#endif
    for(;;) {
        // Consume each pose at most once. Block indefinitely while UI sleeps.
        if(xQueueReceive(inputs,&in,portMAX_DELAY)!=pdTRUE) continue;
        if(xTaskGetTickCount()-in.at>pdMS_TO_TICKS(500)) continue;
        if(seen && in.at-last_at>pdMS_TO_TICKS(500)) orb_gap(&brain);
#ifdef CONFIG_MUSE_BOARD_M5STACK_STICKC_PLUS2
        if(seen && in.at-last_at>pdMS_TO_TICKS(500)) forecast.ready=0;
#endif
        last_at=in.at;
        seen=1;
        TickType_t start=xTaskGetTickCount();
        int64_t before=esp_timer_get_time();
        orb_step(&brain,in.u);
        snapshot(&out);
        unsigned us=(unsigned)(esp_timer_get_time()-before);
        if(us>peak) peak=us;
        xQueueOverwrite(frames,&out);
#ifdef CONFIG_MUSE_BOARD_M5STACK_STICKC_PLUS2
        observe_device(in.u,out.rates,us);
        if(learned<128) learned++;
        if(learned>=128 && before>=next_save) {
            orb_save(&brain);
            next_save=before+900000000LL;
            learned=0;
        }
        if(!brain.phase) orb_stats();
#endif
        if(!brain.phase) {
            ESP_LOGI("spykorbe","n=%u peak_us=%u pulse=%u",out.n,peak,out.pulse);
            peak=0;
        }
        vTaskDelayUntil(&start,pdMS_TO_TICKS(100));
    }
}
static void submit(const float *u) {
    if(!inputs) {
        inputs=xQueueCreate(1,sizeof(OrbInput));
        frames=xQueueCreate(1,sizeof(OrbView));
        if(!inputs || !frames || xTaskCreate(orb_worker,"orbe",4096,NULL,1,NULL)!=pdPASS) {
            if(inputs) vQueueDelete(inputs);
            if(frames) vQueueDelete(frames);
            inputs=frames=NULL;
            return;
        }
    }
    OrbInput in={.at=xTaskGetTickCount()};
    memcpy(in.u,u,sizeof(in.u));
    xQueueOverwrite(inputs,&in);
    xQueuePeek(frames,&view,0);
}
#else
static void submit(const float *u) { orb_step(&brain,u); snapshot(&view); }
#endif
static ORB_RAM uint16_t grid[192*192];
static uint16_t bg;
static int size_px=64;
// LVGL may decode two independent 16-row strips. Only geometry is shared.
static ORB_RAM uint8_t sample_at[512];
static int mapped_px;
static int dirty=1;
static float last=-1, angle;
static uint16_t rgb565(uint32_t c, float light) {
    unsigned r=((c>>16)&255)*light, g=((c>>8)&255)*light, b=(c&255)*light;
    return ((r>>3)<<11)|((g>>2)<<5)|(b>>3);
}
uint32_t muse_pixel_accent(muse_mode_t mode) {
    return mode==MUSE_MODE_ERROR ? orb_rgb[0] : orb_rgb[5];
}
uint32_t muse_pixel_working_accent(void) { return orb_rgb[8]; }
void muse_pixel_set_background(uint32_t rgb) {
    uint16_t next=rgb565(rgb,1);
    if(bg!=next) dirty=1;
    bg=next;
}
void muse_pixel_set_size(int px) {
    size_px=px>0?px:64;
    if(size_px==mapped_px || size_px>(int)sizeof(sample_at)) return;
    for(int i=0;i<size_px;i++) sample_at[i]=(i*192)/size_px;
    mapped_px=size_px;
}
uint16_t muse_pixel_cell_rgb565(int x,int y) {
    return (unsigned)x<64 && (unsigned)y<64 ? grid[(3*y)*192+3*x] : 0;
}
#include "scene.h"
static unsigned revision;
unsigned orb_revision(void);
unsigned orb_revision(void) { return revision; }
void muse_pixel_render(const muse_pose_t *pose) {
    static int off=-1;
    int sleeping=pose->mode==MUSE_MODE_OFF;
    int tick=pose->t-last>=.099f || pose->t<last;
    if(!dirty && sleeping==off && (sleeping || !tick)) return;
    dirty=0;
    off=sleeping;
    revision++;
    for(int i=0;i<192*192;i++) grid[i]=bg;
    if(sleeping) { last=-1; return; }
    if(tick) {
        float u[]={orb_clip(pose->level),orb_clip(pose->happy),orb_clip(pose->working),
                   (float)(pose->mode+1)/MUSE_MODE_COUNT};
        submit(u);
        float dt=last<0 || pose->t<last ? 0 : fminf(.2f,pose->t-last);
        last=pose->t;
        float activity=0;
        for(unsigned f=0;f<11;f++) activity+=view.rates[f];
        // Include subthreshold activity. A silent, uncharged cortex stays still.
        angle+=dt*(sqrtf(view.potential)+3.f*sqrtf(activity/11.f));
        if(angle>6.283185f) angle-=6.283185f;
    }
    scene(angle);
}
void muse_pixel_scale(uint16_t *dst,int stride_px,int x0,int x1,int y0,int y1) {
    if(x0>x1 || y0>y1) return;
    if(size_px==mapped_px && x0>=0 && y0>=0 && x1<size_px && y1<size_px) {
        int previous=-1;
        for(int y=y0;y<=y1;y++,dst+=stride_px) {
            int row=sample_at[y];
            if(row==previous) {
                memcpy(dst,dst-stride_px,(x1-x0+1)*sizeof(*dst));
            } else {
                const uint16_t *src=grid+row*192;
                for(int x=x0;x<=x1;x++) dst[x-x0]=src[sample_at[x]];
                previous=row;
            }
        }
        return;
    }
    for(int y=y0;y<=y1;y++,dst+=stride_px) {
        int row=y*192/size_px;
        for(int x=x0;x<=x1;x++) {
            int col=x*192/size_px;
            dst[x-x0]=(unsigned)row<192 && (unsigned)col<192 ? grid[row*192+col] : 0;
        }
    }
}
