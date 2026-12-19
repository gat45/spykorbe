#pragma once
#include <stdio.h>
#ifdef HOST_VERBOSE
#define ESP_LOGI(tag, fmt, ...) printf("I %s: " fmt "\n", tag, ##__VA_ARGS__)
#else
#define ESP_LOGI(tag, fmt, ...) do { if (0) printf("%s" fmt, tag, ##__VA_ARGS__); } while (0)
#endif
#define ESP_LOGW ESP_LOGI
#define ESP_LOGE ESP_LOGI
