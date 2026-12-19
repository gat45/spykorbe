#pragma once
#include "esp_timer.h"
static inline void vTaskDelay(unsigned ticks) { host_now_us += 1000LL * ticks; }
