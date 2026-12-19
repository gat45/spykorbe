#pragma once
#include <stdatomic.h>
#include <stdint.h>
#include <stddef.h>

enum { VOICE_CAPACITY = 1600 }; // 100 ms of 16 kHz, signed mono PCM
typedef struct {
    int16_t *mono; // VOICE_CAPACITY samples in external RAM
    atomic_uint write, read;
    unsigned phase; // consumer only
} voice_t;

// Single producer. Retry the unwritten suffix on the next pass.
size_t voice_push(voice_t *v, const int16_t *src, size_t count);
// Single consumer. Returns the number of audio frames, zero-fills the rest.
// Output data may be unaligned. Pass only complete frames.
size_t voice_pull(voice_t *v, uint8_t *dst, size_t bytes, unsigned rate, unsigned channels);
void voice_flush(voice_t *v);
