#pragma once
#include <stdbool.h>
#include <esp_heap_caps.h>

/* Garde de ressources sans Muse : heap interne, bloc DMA, PSRAM. */
static inline bool world_guard_ok(void) {
    size_t heap = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    size_t dma  = heap_caps_get_largest_free_block(MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    size_t psram = heap_caps_get_free_size(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    return heap > 32768 && dma > 8192 && psram > 131072;
}