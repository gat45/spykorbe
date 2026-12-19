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
enum { ROUTE_LOCAL, ROUTE_HFP, ROUTE_MUSIC };
void plus2_route_set(unsigned mode);
unsigned plus2_route_get(void);
void plus2_hfp_flush(void);

bool plus2_take_key(bool in_call);
