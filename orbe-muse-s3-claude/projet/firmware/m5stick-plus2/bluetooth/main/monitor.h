#pragma once
#include "esp_attr.h"
#include "esp_log.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "orb_world.h"
#include "orb_budget.h"

// The experiment has different inputs from Muse. Never write these weights
// or transition counts to L's brain1/world1 checkpoints.
static EXT_RAM_BSS_ATTR Orb cortex;
static EXT_RAM_BSS_ATTR OrbWorld world;
static OrbBudget budget;
static WorldPrediction prediction;

static void observe(unsigned phase, bool linked, bool playing, bool report)
{
    const unsigned ram = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
    const unsigned ps = MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT;
    static unsigned last_report, last_phase = WM_PHASES;
    static int64_t last;
    int64_t t = esp_timer_get_time();
    if (t - last < 100000 && phase == last_phase && !report) return;

    WorldSample s = {
        .ms = (uint32_t)(t / 1000), .phase = phase,
        .value = {heap_caps_get_free_size(ram),
                  heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA),
                  heap_caps_get_free_size(ps), heap_caps_get_largest_free_block(ps), 0}
    };
    float u[] = {linked, playing, orb_clip(s.value[WM_RAM]/524288.f),
                 orb_clip(s.value[WM_PSRAM]/2097152.f)};
    int64_t start = esp_timer_get_time();
    bool busy = phase == WM_SPEAK || phase == WM_TRANSFER || phase == WM_SCAN;
    orb_budget_step(&budget, &cortex, u, s.ms, busy || orb_anticipates_audio(&prediction));
    s.value[WM_COMPUTE] = esp_timer_get_time() - start;
    WorldPrediction p = prediction = world_step(&world, &s);
    if (report || last_phase != phase || s.ms - last_report >= 5000) {
        ESP_LOGI("radio", "phase=%u neurons=%u ram=%u min=%u block=%u dma=%u ext=%u ext_block=%u",
                 phase, 100u + cortex.large*100u, (unsigned)s.value[WM_RAM],
                 (unsigned)heap_caps_get_minimum_free_size(ram),
                 (unsigned)heap_caps_get_largest_free_block(ram), (unsigned)s.value[WM_DMA_BLOCK],
                 (unsigned)s.value[WM_PSRAM], (unsigned)s.value[WM_PS_BLOCK]);
        ESP_LOGI("radio", "next_ram=%u next_ext=%u support=%u used=%u scored=%u",
                 (unsigned)p.expected[WM_RAM], (unsigned)p.expected[WM_PSRAM],
                 p.support, p.used, world.scored);
        last_report = s.ms;
    }
    last_phase = phase;
    last = t;
}
