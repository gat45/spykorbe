#pragma once
#include "orb_world.h"
#include "muse_voice.h"
#include "muse_wifi.h"

// The Orbe worker is the sole owner. No transcripts, audio or network IDs.
static ORB_RAM OrbWorld world;
static WorldPrediction prediction;
static unsigned world_phase, world_since_save, world_deferred;
static uint32_t world_saved;
static bool world_readonly;
_Static_assert(sizeof(OrbWorld)<=2560, "Check Plus2 PSRAM budget");
_Static_assert(MUSE_MODE_BOOT==0 && MUSE_MODE_IDLE==1 && MUSE_MODE_LISTENING==2 &&
               MUSE_MODE_THINKING==3 && MUSE_MODE_SPEAKING==4 && MUSE_MODE_ERROR==5 &&
               MUSE_MODE_OFF==6 && MUSE_MODE_COUNT==7,"Recheck Muse state mapping");

static void world_load(void) {
    nvs_handle_t h;
    WorldMemory *m=&world.memory;
    size_t n=sizeof(*m);
    esp_err_t e=nvs_open("spykorbe",NVS_READONLY,&h);
    if(e==ESP_OK){
        e=nvs_get_blob(h,"world1",m,&n);
        nvs_close(h);
    }
    if(e==ESP_ERR_NVS_NOT_FOUND) return;
    if(e==ESP_OK && n==sizeof(*m) && world_valid(m)){
        world_saved=m->checksum;
        ESP_LOGI("spykorbe","world restored");
    } else {
        memset(m,0,sizeof(*m));
        world_readonly=true;
        ESP_LOGW("spykorbe","world read-only");
    }
}

static void world_save(void) {
    WorldMemory *m=&world.memory;
    if(world_readonly || world_since_save<128) return;
    m->version=WORLD_SCHEMA;
    m->checksum=world_checksum(m);
    if(m->checksum==world_saved) return;
    nvs_stats_t stats;
    if(nvs_get_stats(NULL,&stats)!=ESP_OK || stats.free_entries<128+sizeof(*m)/32+4) return;
    nvs_handle_t h;
    esp_err_t e=nvs_open("spykorbe",NVS_READWRITE,&h);
    if(e==ESP_OK){
        e=nvs_set_blob(h,"world1",m,sizeof(*m));
        if(e==ESP_OK) e=nvs_commit(h);
        nvs_close(h);
    }
    if(e==ESP_OK){ world_saved=m->checksum; world_since_save=0; }
    ESP_LOGI("spykorbe","world save=%s",esp_err_to_name(e));
}

static unsigned world_context(void) {
    muse_mode_t mode=muse_state_mode(NULL);
    if(muse_voice_in_call()){
        if(mode==MUSE_MODE_LISTENING) return WM_CALL_LISTEN;
        if(mode==MUSE_MODE_THINKING) return WM_CALL_THINK;
        if(mode==MUSE_MODE_SPEAKING) return WM_CALL_SPEAK;
        return WM_CALL_OTHER;
    }
    if(muse_wifi_scanning()) return WM_SCAN;
    if(mode==MUSE_MODE_IDLE && muse_voice_wifi_busy()) return WM_TRANSFER;
    return (unsigned)mode;
}

static void world_observe(unsigned us) {
    const unsigned ram=MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT;
    const unsigned ext=MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT;
    WorldSample s={
        .ms=(uint32_t)(esp_timer_get_time()/1000),
        .phase=world_context(),
        .value={heap_caps_get_free_size(ram),
                heap_caps_get_largest_free_block(MALLOC_CAP_DMA|MALLOC_CAP_INTERNAL),
                heap_caps_get_free_size(ext),heap_caps_get_largest_free_block(ext),
                us>1000000u ? 1000000u : us}
    };
    unsigned before=world.scored;
    prediction=world_step(&world,&s);
    world_since_save+=world.scored-before;
    bool report=world.scored>=128;
    if(s.phase!=world_phase || report){
        ESP_LOGI("spykorbe","world phase=%u next=%u evidence=%u used=%u ram=%u dma=%u ext=%u block=%u cost=%u",
            s.phase,prediction.next,prediction.support,prediction.used,
            (unsigned)prediction.expected[0],(unsigned)prediction.expected[1],
            (unsigned)prediction.expected[2],(unsigned)prediction.expected[3],(unsigned)prediction.expected[4]);
    }
    world_phase=s.phase;
    if(report){
        ESP_LOGI("spykorbe","world scored=%u hits=%u hold=%u gaps=%u deferred=%u",
            world.scored,world.hits,world.baseline_hits,world.gaps,world_deferred);
        for(unsigned j=0;j<WM_DIMS;j++){
            ESP_LOGI("spykorbe","world metric=%u mae=%u hold=%u",j,
                (unsigned)(world.model_abs[j]/world.scored+.5f),
                (unsigned)(world.baseline_abs[j]/world.scored+.5f));
            world.model_abs[j]=world.baseline_abs[j]=0;
        }
        world.scored=world.hits=world.baseline_hits=world.gaps=world_deferred=0;
    }
}
