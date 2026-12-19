// Host only. Read the pinned 24 kHz test clip and match Muse's Q16 24->16 kHz conversion.
#define MINIMP3_IMPLEMENTATION
#include "minimp3.h"
#include <stdio.h>
#include <stdint.h>

int main(void)
{
    static unsigned char mp3[22125];
    int16_t pcm[MINIMP3_MAX_SAMPLES_PER_FRAME];
    mp3dec_t decoder;
    mp3dec_init(&decoder);
    if (fread(mp3, 1, sizeof mp3, stdin) != sizeof mp3) return 1;
    unsigned pos = 0, total = 0;
    int32_t prev = 0;
    for (size_t off = 0; off < sizeof mp3;) {
        mp3dec_frame_info_t info;
        int n = mp3dec_decode_frame(&decoder, mp3 + off, sizeof mp3 - off, pcm, &info);
        if (!info.frame_bytes) break;
        off += info.frame_bytes;
        if (!n) continue;
        if (info.hz != 24000 || info.channels < 1 || info.channels > 2) return 2;
        if (info.channels == 2) {
            for (int i = 0; i < n; ++i) pcm[i] = (pcm[i*2] + pcm[i*2+1]) / 2;
        }
        while ((pos >> 16) < (unsigned)n) {
            unsigned i = pos >> 16;
            int32_t a = i ? pcm[i-1] : prev;
            int16_t value = a + (((int64_t)(pcm[i] - a) * (pos & 65535)) >> 16);
            if (fwrite(&value, sizeof value, 1, stdout) != 1) return 3;
            total++;
            pos += 3u << 15;
        }
        pos -= (unsigned)n << 16;
        prev = pcm[n-1];
    }
    return total != 58752 || fflush(stdout) == EOF;
}
