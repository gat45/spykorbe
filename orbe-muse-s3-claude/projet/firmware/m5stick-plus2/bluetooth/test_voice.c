#include "player.h"
#include "retry.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static int16_t input[58753];
static int16_t samples[VOICE_CAPACITY];
static voice_t v = {.mono=samples};

static void stream(unsigned rate, unsigned channels)
{
    voice_flush(&v);
    uint8_t out[1 + 4*513];
    unsigned sent = 0, frames = 0, peak = 0;
    for (unsigned tick = 0; tick < 5000; tick++) {
        unsigned n = 1 + (tick * 167) % 700;
        if (n > 58753 - sent) n = 58753 - sent;
        sent += voice_push(&v, input + sent, n);
        unsigned want = 1 + (tick * 197) % 513;
        unsigned bytes = 2 * channels * want;
        memset(out, 0x7f, sizeof out);
        unsigned got = voice_pull(&v, out+1, bytes, rate, channels);
        assert(out[0] == 0x7f && got <= want);
        for (unsigned i = 0; i < got; ++i, ++frames) {
            uint64_t pos = (uint64_t)frames * 16000;
            unsigned j = pos / rate;
            assert(j < 58752);
            int32_t a = input[j], b = input[j+1];
            int32_t expected = (a + ((int64_t)(b-a) * (int64_t)(pos % rate)) / rate) / 4;
            int16_t sample;
            for (unsigned c = 0; c < channels; ++c) {
                memcpy(&sample, out+1+2*(i*channels+c), 2);
                assert(sample == expected);
            }
            unsigned magnitude = sample < 0 ? -sample : sample;
            if (peak < magnitude) peak = magnitude;
        }
        for (unsigned j = got*2*channels; j < bytes; j++) assert(out[1+j] == 0);
        if (!got && sent == 58753) break;
    }
    assert(frames == ((uint64_t)58752*rate+15999)/16000 && peak <= 8192 && peak);
    printf("rate=%u channels=%u frames=%u peak=%u\n", rate, channels, frames, peak);
}

static void lifecycle(void)
{
    retry_t retry = {0};
    assert(!retry_schedule(&retry, 0));
    retry.enabled = true;
    int64_t now = 10000000000LL;
    for (unsigned i=0; i<3; ++i) {
        assert(retry_schedule(&retry, now));
        assert(retry.at - now == (2000000LL << i));
        now = retry.at;
    }
    assert(!retry_schedule(&retry, now) && !retry.at && !retry.enabled);

    static player_t p = {.ring.mono=samples};
    uint8_t out[512];
    const unsigned rates[] = {44100,48000};
    for (unsigned pass=0; pass<2; ++pass) {
        unsigned rate = rates[pass];
        atomic_store(&p.state, FLUSH_REQUEST);
        assert(player_read(&p, out, sizeof out) == sizeof out);
        assert(atomic_load(&p.state) == FLUSHED);
        for (size_t j=0; j<sizeof out; ++j) assert(!out[j]);
        player_feed(&p, input, 58752, rate, 2);
        assert(atomic_load(&p.state) == STREAMING);
        if (!pass) {
            for (int j=0; j<60; ++j) player_read(&p, out, sizeof out);
            assert(p.underruns && p.remaining);
            assert(!player_read(&p, NULL, -1));
            assert(atomic_load(&p.state) == CANCELLED);
            continue;
        }
        for (int j=0; j<1500 && atomic_load(&p.state) == STREAMING; ++j) {
            if (!(j%4)) player_feed(&p, input, 58752, rate, 2);
            assert(player_read(&p, out, sizeof out) == sizeof out);
        }
        assert(atomic_load(&p.state) == DRAINED && !p.underruns && !p.remaining);
        assert(p.cursor == 58753);
        player_read(&p, out, sizeof out);
        for (size_t j=0; j<sizeof out; ++j) assert(!out[j]);
    }
}

int main(int argc, char **argv)
{
    if (argc == 2) {
        FILE *f = fopen(argv[1],"rb");
        assert(f && fread(input, sizeof(*input), 58752, f) == 58752);
        assert(fgetc(f) == EOF);
        fclose(f);
    } else {
        for (unsigned i=0; i<58752; ++i)
            input[i] = i%2 ? INT16_MAX : INT16_MIN;
    }
    lifecycle();
    assert(sizeof samples == 3200);
    uint8_t bytes[12];
    assert(voice_push(&v, input, 2000) == 1600);
    assert(!voice_push(&v, input, 1));
    assert(!voice_pull(&v, bytes, 9, 44100, 2));
    assert(!voice_pull(&v, bytes, 12, 8000, 1));
    assert(!voice_pull(&v, bytes, 12, 48000, 3));
    assert(voice_pull(&v, bytes, 12, 44100, 2) == 3);
    voice_flush(&v);
    memset(bytes, 77, sizeof bytes);
    assert(!voice_pull(&v, bytes, sizeof bytes, 44100, 2));
    for (unsigned i=0; i<sizeof bytes; ++i) assert(!bytes[i]);
    unsigned rates[] = {16000,32000,44100,48000};
    for (unsigned j=0; j<4; ++j)
        for (unsigned c=1; c<=2; ++c) stream(rates[j],c);
}
