// File PCM HFP (portage C11 de bluetooth/hf_pcm.h).
// Un producteur et un consommateur par sens. PCM stocke a 16 kHz.
// HFP_SAMPLES = 1600 = 100 ms a 16 kHz (valeur d'origine).
#pragma once

#include <stdatomic.h>
#include <stdint.h>
#include <string.h>

enum { HFP_SAMPLES = 1600 };

typedef struct {
    int16_t *pcm;
    atomic_uint w, r, lost, shortfall;
} HfpQueue;

static inline unsigned hfp_q_space(HfpQueue *q) {
    unsigned w = atomic_load(&q->w), r = atomic_load(&q->r);
    return HFP_SAMPLES - (w + 2 * HFP_SAMPLES - r) % (2 * HFP_SAMPLES);
}

// repeat = 2 pour etaler du 8 kHz (CVSD) vers le stockage 16 kHz, 1 sinon.
static inline void hfp_q_push(HfpQueue *q, const void *src, unsigned n, unsigned repeat, int gain) {
    const uint8_t *bytes = (const uint8_t *)src;
    unsigned w = atomic_load(&q->w);
    unsigned space = hfp_q_space(q) / repeat;
    if (n > space) {
        atomic_fetch_add(&q->lost, n - space);
        n = space;
    }
    for (unsigned i = 0; i < n; i++) {
        int16_t v;
        memcpy(&v, bytes + 2 * i, 2);
        for (unsigned j = 0; j < repeat; j++) {
            q->pcm[w % HFP_SAMPLES] = (int16_t)((int32_t)v * gain / 100);
            w = (w + 1) % (HFP_SAMPLES * 2);
        }
    }
    atomic_store(&q->w, w);
}

// decimate = 2 pour extraire du 8 kHz (CVSD) depuis le stockage 16 kHz.
static inline unsigned hfp_q_pop(HfpQueue *q, void *dst, unsigned n, unsigned decimate) {
    uint8_t *bytes = (uint8_t *)dst;
    unsigned r = atomic_load(&q->r);
    unsigned available = (HFP_SAMPLES - hfp_q_space(q)) / decimate;
    unsigned count = available < n ? available : n;
    for (unsigned i = 0; i < count; i++) {
        int32_t sum = 0;
        for (unsigned j = 0; j < decimate; j++) {
            sum += q->pcm[r % HFP_SAMPLES];
            r = (r + 1) % (HFP_SAMPLES * 2);
        }
        int16_t v = (int16_t)(sum / (int)decimate);
        memcpy(bytes + 2 * i, &v, 2);
    }
    atomic_store(&q->r, r);
    if (count < n) {
        memset(bytes + count * 2, 0, (n - count) * 2);
        atomic_fetch_add(&q->shortfall, n - count);
    }
    return count;
}
