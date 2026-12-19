// Adaptateur ESP-IDF (C++). Non compile dans l'environnement hote faute de
// toolchain Xtensa/ESP-IDF ; squelette aligne sur orb_worker.h.
#include "orbe_app.hpp"

#if defined(ESP_PLATFORM)

#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

namespace {

orbe::App g_app;

orbe::Snapshot g_published = {};
portMUX_TYPE g_pub_lock = portMUX_INITIALIZER_UNLOCKED;

// Entrees fournies par le SDK Muse (muse_state_*, muse_voice_*). A cabler
// lors de l'integration dans le SDK ; declarations faibles pour documenter.
extern "C" float muse_state_level(void);
extern "C" float muse_state_happiness(void);
extern "C" unsigned muse_state_mode(void *);
extern "C" unsigned muse_voice_call_view(void);
extern "C" int muse_voice_reply_waiting(void);
extern "C" int muse_voice_wifi_busy(void);

orbe::Inputs read_inputs() {
    orbe::Inputs in = {};
    in.now_ms = (uint32_t)(esp_timer_get_time() / 1000);
    in.mode = (orbe::Mode)muse_state_mode(nullptr);
    in.call = (orbe::VoiceView)muse_voice_call_view();
    in.in_call = in.call != orbe::VoiceView::None;
    in.raw_level = muse_state_level();
    in.happiness = muse_state_happiness();
    in.reply_waiting = muse_voice_reply_waiting() != 0;
    in.wifi_busy = muse_voice_wifi_busy() != 0;
    return in;
}

orbe::Resources read_resources() {
    orbe::Resources r = {};
    r.value[orbe::WM_RAM] = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    r.value[orbe::WM_DMA_BLOCK] = heap_caps_get_largest_free_block(MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    r.value[orbe::WM_PSRAM] = heap_caps_get_free_size(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    r.value[orbe::WM_PS_BLOCK] = heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    r.value[orbe::WM_COMPUTE] = 0;
    return r;
}

} // namespace

extern "C" void orbe_worker_task(void *arg) {
    (void)arg;
    TickType_t last = xTaskGetTickCount();
    for (;;) {
        const int64_t before = esp_timer_get_time();
        const orbe::Inputs in = read_inputs();
        orbe::Resources res = read_resources();
        const orbe::Snapshot &snap = g_app.tick(in, res);
        taskENTER_CRITICAL(&g_pub_lock);
        g_published = snap;
        taskEXIT_CRITICAL(&g_pub_lock);
        res.value[orbe::WM_COMPUTE] = (uint32_t)(esp_timer_get_time() - before);
        // Jamais de rattrapage en rafale : un tick saute est un tick perdu.
        if (!xTaskDelayUntil(&last, pdMS_TO_TICKS(100))) vTaskDelay(1);
    }
}

extern "C" void app_main(void) {
    // Meme priorite basse (1) que le worker d'origine, cœur 1.
    xTaskCreatePinnedToCore(orbe_worker_task, "orbe", 4096, nullptr, 1, nullptr, 1);
}

#endif // ESP_PLATFORM
