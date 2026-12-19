#include <stdio.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_log.h"
#include "lang_model.h"
#include "world_guard.h"
#include "finite_guard.h"
#include "agent_personality.h"

static const char *TAG = "lang_main";

void app_main(void) {
    ESP_LOGI(TAG, "init lang model");
    if (lang_model_init() != ESP_OK) { ESP_LOGE(TAG, "init failed"); return; }

    // prompt tokenise cote PC (exemple : "Le petit chat" -> ids)
    int prompt[] = { 100, 200, 300 };  // placeholder, remplacer par vrais ids
    int out[32];

    while (1) {
        if (world_guard_ok()) {
            int n = lang_model_generate(prompt, 3, out, 16);
            ESP_LOGI(TAG, "generated %d tokens", n);
            for (int i = 0; i < n; i++) ESP_LOGI(TAG, "  tok=%d", out[i]);
            lang_model_reset();
        } else {
            ESP_LOGW(TAG, "resources low, skip inference");
        }
        vTaskDelay(pdMS_TO_TICKS(5000));
    }
}