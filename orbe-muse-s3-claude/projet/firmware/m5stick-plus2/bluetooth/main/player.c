#include "player.h"
#include <string.h>

void player_feed(player_t *p, const int16_t *clip, size_t count, unsigned rate, unsigned channels)
{
    unsigned state = atomic_load(&p->state);
    if (state != STREAMING && state != FLUSHED) return;
    if (state == FLUSHED) {
        p->rate = rate;
        p->channels = channels;
        p->remaining = ((uint64_t)count * rate + 15999) / 16000;
        p->underruns = 0;
        p->cursor = 0;
    }
    if (p->cursor < count)
        p->cursor += voice_push(&p->ring, clip + p->cursor, count - p->cursor);
    if (p->cursor == count) {
        int16_t zero = 0;
        p->cursor += voice_push(&p->ring, &zero, 1);
    }
    if (state == FLUSHED)
        atomic_compare_exchange_strong(&p->state, &state, STREAMING);
}

int32_t player_read(player_t *p, uint8_t *dst, int32_t bytes)
{
    unsigned state = atomic_load(&p->state);
    if (bytes == -1) {
        voice_flush(&p->ring);
        atomic_store(&p->state, CANCELLED);
        return 0;
    }
    if (!dst || bytes <= 0) return 0;
    if (state != STREAMING) {
        if (state == FLUSH_REQUEST) {
            voice_flush(&p->ring);
            atomic_compare_exchange_strong(&p->state, &state, FLUSHED);
        }
        memset(dst, 0, bytes);
        return bytes;
    }
    unsigned actual = voice_pull(&p->ring, dst, bytes, p->rate, p->channels);
    if (actual >= p->remaining) {
        p->remaining = 0;
        atomic_compare_exchange_strong(&p->state, &state, DRAINED);
    } else {
        p->remaining -= actual;
        if (actual * p->channels * 2 < (unsigned)bytes) p->underruns++;
    }
    return bytes;
}
