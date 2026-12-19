#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include "esp_err.h"
esp_err_t plus2_hfp_init(void);
void plus2_hfp_select(uint8_t *peer);
void plus2_hfp_cancel(void);
void plus2_hfp_tick(void);
void plus2_hfp_stats(void);
bool plus2_hfp_busy(void);
void plus2_hfp_call(bool active);
bool plus2_hfp_read(int16_t *samples,size_t frames);
bool plus2_hfp_write(const int16_t *samples,size_t frames,int volume);
void plus2_hfp_flush(void);
