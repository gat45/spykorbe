#pragma once
#include <stdatomic.h>

// A single worker owns brain, learning, forecasts and publication. LVGL can
// sample the newest complete snapshot, but never drives the learning clock.
static _Atomic(QueueHandle_t) visible_frames;
void orb_start(void);

static void orb_worker(void *arg)
{
    QueueHandle_t frames = arg;
    OrbView out = {0};
    unsigned peak=0, learned=0;
    float level=0;
    TickType_t last_at=0;
    bool seen=false;
    orb_load(&brain);
    world_load();
    int64_t next_save=esp_timer_get_time()+30000000LL;
    for (;;) {
        TickType_t start=xTaskGetTickCount();
        muse_mode_t mode=muse_state_mode(NULL);
        if(mode==MUSE_MODE_OFF) {
            vTaskDelay(pdMS_TO_TICKS(250));
            continue;
        }
        if(seen && start-last_at>pdMS_TO_TICKS(500)) {
            orb_gap(&brain);
            forecast.ready=0;
            level=0;
        }
        last_at=start;
        seen=true;
        muse_voice_view_t call=muse_voice_call_view();
        float raw=muse_state_level();
        if(call!=MUSE_VOICE_VIEW_NONE &&
           ((mode==MUSE_MODE_LISTENING)!=(call==MUSE_VOICE_VIEW_LISTENING))) raw=0;
        level+=(raw-level)*(raw>level?.6f:.2f);
        if(mode==MUSE_MODE_SPEAKING && muse_voice_reply_waiting()) mode=MUSE_MODE_IDLE;
        float u[]={orb_clip(level),orb_clip(muse_state_happiness()),
                   call==MUSE_VOICE_VIEW_WORKING,(float)(mode+1)/MUSE_MODE_COUNT};
        int64_t before=esp_timer_get_time();
        orb_step(&brain,u);
        snapshot(&out);
        unsigned us=(unsigned)(esp_timer_get_time()-before);
        if(us>peak) peak=us;
        xQueueOverwrite(frames,&out);
        observe_device(u,out.rates,us);
        world_observe(us);
        if(learned<128) learned++;
        if(learned>=128 && before>=next_save) {
            if(world_defer(world_phase,&prediction) || muse_voice_wifi_busy()){
                world_deferred++;
                next_save=before+1000000LL;
            } else {
                orb_save(&brain);
                if(!muse_voice_wifi_busy()) world_save();
                next_save=before+900000000LL;
                learned=0;
            }
        }
        if(!brain.phase) {
            orb_stats();
            ESP_LOGI("spykorbe","n=%u peak_us=%u pulse=%u",out.n,peak,out.pulse);
            peak=0;
        }
        // Never catch up a missed tick with a burst of CPU work.
        if(!xTaskDelayUntil(&start,pdMS_TO_TICKS(100))) vTaskDelay(1);
    }
}

void orb_start(void)
{
    if(atomic_load(&visible_frames)) return;
    QueueHandle_t frames=xQueueCreate(1,sizeof(OrbView));
    if(!frames || xTaskCreate(orb_worker,"orbe",4096,frames,1,NULL)!=pdPASS) {
        if(frames) vQueueDelete(frames);
        ESP_LOGE("spykorbe","worker unavailable");
        return;
    }
    atomic_store(&visible_frames,frames);
}

static void submit(const float *unused)
{
    (void)unused;
    QueueHandle_t frames=atomic_load(&visible_frames);
    if(frames) xQueuePeek(frames,&view,0);
}
