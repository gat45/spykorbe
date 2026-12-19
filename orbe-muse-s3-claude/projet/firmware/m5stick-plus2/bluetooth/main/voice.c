#include "voice.h"
#include <string.h>

// The sequence wraps at exactly twice the capacity. Wrapping a uint32_t
// counter at 2^32 would skip samples because 1600 is not a power of two.
enum { CYCLE = 2 * VOICE_CAPACITY };

size_t voice_push(voice_t *v, const int16_t *src, size_t count)
{
    unsigned w = atomic_load_explicit(&v->write, memory_order_relaxed);
    unsigned r = atomic_load_explicit(&v->read, memory_order_acquire);
    unsigned free = VOICE_CAPACITY - (w + CYCLE - r) % CYCLE;
    if (count > free) count = free;
    if (!count) return 0;
    unsigned offset = w % VOICE_CAPACITY;
    size_t first = VOICE_CAPACITY - offset;
    if (first > count) first = count;
    memcpy(v->mono + offset, src, first * sizeof(*src));
    memcpy(v->mono, src + first, (count - first) * sizeof(*src));
    atomic_store_explicit(&v->write, (w + count) % CYCLE, memory_order_release);
    return count;
}

void voice_flush(voice_t *v)
{
    unsigned w = atomic_load_explicit(&v->write, memory_order_acquire);
    v->phase = 0;
    atomic_store_explicit(&v->read, w, memory_order_release);
}

size_t voice_pull(voice_t *v, uint8_t *dst, size_t bytes, unsigned rate, unsigned channels)
{
    if (!dst || !bytes) return 0;
    if ((channels != 1 && channels != 2) ||
        (rate != 16000 && rate != 32000 && rate != 44100 && rate != 48000) ||
        bytes % (2 * channels)) {
        memset(dst, 0, bytes);
        return 0;
    }
    const unsigned denom = rate / 100;
    const unsigned stride = 2 * channels;
    unsigned r = atomic_load_explicit(&v->read, memory_order_relaxed);
    unsigned w = atomic_load_explicit(&v->write, memory_order_acquire);
    unsigned left = (w + CYCLE - r) % CYCLE;
    size_t frames = 0;
    // Leave one sample for interpolation across producer writes. At EOF
    // the producer appends one zero sample, consumed only as lookahead.
    while (left >= 2 && bytes >= stride) {
        int32_t a = v->mono[r % VOICE_CAPACITY];
        int32_t b = v->mono[(r + 1) % VOICE_CAPACITY];
        int32_t delta = (b - a) * (int32_t)v->phase;
        // Attenuate speech by 12 dB. Never change remote volume.
        int16_t sample = (a + delta / (int32_t)denom) / 4;
        memcpy(dst, &sample, 2);
        if (channels == 2) memcpy(dst + 2, &sample, 2);
        dst += stride;
        bytes -= stride;
        frames++;
        v->phase += 160;
        if (v->phase >= denom) {
            v->phase -= denom;
            if (++r == CYCLE) r = 0;
            left--;
        }
    }
    atomic_store_explicit(&v->read, r, memory_order_release);
    if (bytes) memset(dst, 0, bytes);
    return frames;
}
