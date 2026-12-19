// Host check of pop.h: faces covered at every size, fan-out lists consistent, prediction error
// and host step time for n = 50..4000 against the trained 100/200 cortex (orb_step).
// A host time does not validate the board (Xtensa, PSRAM): it only ranks the sizes.
#include <assert.h>
#include <stdio.h>
#include <time.h>
#include "avatar/pop.h"

static double now_s(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + t.tv_nsec * 1e-9; }

/* Inputs like Muse's: level, happy, working, mode; slow cycles, bursts of speech, noise. */
static void pose(unsigned t, float u[4], unsigned *seed) {
    *seed = *seed * 1664525u + 1013904223u;
    float noise = ((*seed >> 9) & 1023) / 1023.f - .5f;
    unsigned mode = (t / 60) % 5;
    u[0] = mode == 3 ? .5f + .4f * sinf(t * .9f) + .1f * noise : .05f;
    u[1] = .5f + .4f * sinf(t * .031f);
    u[2] = mode == 2 ? .8f : .1f + .05f * noise;
    u[3] = (mode + 1) / 9.f;
}

static Orb brain;

int main(void) {
    const unsigned sizes[] = {50, 100, 200, 500, 1000, 2000, 4000};
    const unsigned steps = 3000, skip = 200;
    /* Reference: the trained cortex as it runs today. */
    {
        memset(&brain, 0, sizeof brain);
        unsigned seed = 18341; double err = 0, t0 = now_s();
        float u[4];
        for (unsigned t = 0; t < steps; t++) {
            pose(t, u, &seed);
            if (t >= skip) for (int j = 0; j < 4; j++) { float e = u[j] - brain.net[brain.large].pred[j]; err += e * e; }
            orb_step(&brain, u);
        }
        printf("orb_step (100/200)  mse=%.6f  host_us/step=%.1f\n", err / ((steps - skip) * 4), (now_s() - t0) / steps * 1e6);
    }
    for (unsigned s = 0; s < sizeof sizes / sizeof *sizes; s++) {
        OrbPop p;
        assert(!orb_pop_build(&p, sizes[s], NULL, 0, NULL));
        for (int f = 0; f < 11; f++) assert(p.count[f] > 0);   /* eleven faces at every size */
        unsigned nodes = 0;
        for (unsigned c = 0; c < 20; c++) for (unsigned i = c; i < p.n; i += 20) { nodes++; break; }
        assert(nodes == 20);                                    /* twenty capacities */
        assert(p.out_off[p.n] == p.syn);
        for (unsigned e = 0; e < p.syn; e++) assert(p.out_dst[e] < p.n);
        unsigned seed = 18341, spikes = 0; double err = 0, t0 = now_s();
        float u[4];
        for (unsigned t = 0; t < steps; t++) {
            pose(t, u, &seed);
            if (t >= skip) for (int j = 0; j < 4; j++) { float e = u[j] - p.net.pred[j]; err += e * e; }
            orb_pop_step(&p, u);
            for (unsigned i = 0; i < (p.n + 7) / 8; i++) spikes += __builtin_popcount(p.fired[i]);
        }
        printf("pop n=%-4u syn=%-5u bytes=%-7u mse=%.6f  spikes/step=%.1f  host_us/step=%.1f\n", p.n, p.syn, p.bytes,
               err / ((steps - skip) * 4), (double)spikes / steps, (now_s() - t0) / steps * 1e6);
        orb_pop_free(&p);
    }
    return 0;
}
