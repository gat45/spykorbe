#pragma once
#include "voice.h"

// One application task controls playback. The Bluedroid task owns the reader.
// Cancellation is asynchronous. A fresh stream cannot start until the reader
// has acknowledged the flush, even if the previous link disappeared abruptly.
enum { QUIET, FLUSH_REQUEST, FLUSHED, STREAMING, DRAINED, CANCELLED };
typedef struct {
    voice_t ring;
    atomic_uint state;
    unsigned rate, channels, remaining, underruns;
    size_t cursor;
} player_t;

void player_feed(player_t *p, const int16_t *clip, size_t count, unsigned rate, unsigned channels);
int32_t player_read(player_t *p, uint8_t *dst, int32_t bytes);
