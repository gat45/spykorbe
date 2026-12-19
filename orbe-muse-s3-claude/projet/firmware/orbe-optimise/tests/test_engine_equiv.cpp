// Equivalence bit a bit entre le moteur d'origine (cortex.h, C) et le portage C++.
// 4096 pas de la sequence de check.c (avec gap a t=2048), puis gap sur NaN.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>

#include "../engine/orbe_engine.hpp"

extern "C" {
typedef struct {
    float v, a, x, y;
    unsigned char refractory, spike, precision, stable;
} OrigCellView;
void orig_fill_inputs(float *out, int steps);
void orig_reset(void);
void orig_step(const float *u);
void orig_gap(void);
unsigned orig_phase(void);
unsigned orig_large(void);
unsigned orig_pulse(void);
unsigned orig_samples(void);
unsigned orig_sizeof_orb(void);
float orig_loss(void);
void orig_rates(float out[11]);
void orig_pred(float out[4]);
void orig_fired(unsigned char out[25]);
int orig_cell(unsigned i, OrigCellView *out);
}

static int float_bits_equal(float a, float b) { return std::memcmp(&a, &b, sizeof(float)) == 0; }

int main(void) {
    enum { STEPS = 4096 };
    static float in[STEPS][4];
    orig_fill_inputs(&in[0][0], STEPS);
    orig_reset();
    orbe::Engine eng;

    if (orig_sizeof_orb() != sizeof(orbe::Orb)) {
        std::printf("FAIL sizeof(Orb): original=%u port=%zu\n", orig_sizeof_orb(), sizeof(orbe::Orb));
        return 1;
    }

    long mismatches = 0;
    double maxdiff = 0;
    int first_step = -1;
    unsigned grow = 0, shrink = 0, bits_mask = 0, hits = 0;

    auto report = [&](float a, float b, int step, const char *what) {
        if (!float_bits_equal(a, b)) {
            mismatches++;
            double d = std::fabs((double)a - (double)b);
            if (d > maxdiff) maxdiff = d;
            if (first_step < 0) {
                first_step = step;
                std::printf("first mismatch step=%d field=%s orig=%.9g port=%.9g\n", step, what, a, b);
            }
        }
    };

    for (int t = 0; t < STEPS; t++) {
        if (t == 2048) {
            orig_gap();
            eng.gap();
        }
        const unsigned old = orig_large();
        orig_step(in[t]);
        eng.step(in[t]);

        grow += orig_large() > old;
        shrink += orig_large() < old;
        if (orig_phase() != eng.orb.phase) mismatches++;
        if (orig_large() != eng.orb.large) mismatches++;
        if (orig_pulse() != eng.orb.pulse) mismatches++;
        if (orig_samples() != eng.orb.net[eng.orb.large].samples) mismatches++;
        float l = orig_loss();
        report(l, eng.orb.net[eng.orb.large].loss, t, "loss");

        float r0[11], r1[11], p0[4], p1[4];
        unsigned char f0[25], f1[25];
        orig_rates(r0);
        std::memcpy(r1, eng.orb.net[eng.orb.large].rates, sizeof r1);
        orig_pred(p0);
        std::memcpy(p1, eng.orb.net[eng.orb.large].pred, sizeof p1);
        orig_fired(f0);
        std::memcpy(f1, eng.orb.fired[eng.orb.large], sizeof f1);
        for (int i = 0; i < 11; i++) {
            report(r0[i], r1[i], t, "rate");
            if (r0[i] < 0 || r0[i] > 1) mismatches++;
            hits += r0[i] > 0;
        }
        for (int i = 0; i < 4; i++) {
            report(p0[i], p1[i], t, "pred");
            if (p0[i] < 0 || p0[i] > 1) mismatches++;
        }
        if (std::memcmp(f0, f1, sizeof f0) != 0) mismatches++;
        const unsigned n = 100 + 100 * orig_large();
        for (unsigned i = 0; i < n; i++) {
            OrigCellView c;
            orig_cell(i, &c);
            const orbe::Cell &p = eng.orb.cells[100 * orig_large() + i];
            report(c.v, p.v, t, "cell.v");
            report(c.a, p.a, t, "cell.a");
            report(c.x, p.x, t, "cell.x");
            report(c.y, p.y, t, "cell.y");
            if (c.refractory != p.refractory || c.spike != p.spike || c.precision != p.precision ||
                c.stable != p.stable)
                mismatches++;
            bits_mask |= 1u << p.precision;
        }
    }

    std::printf("steps=%d growth=%u decrease=%u precision_mask=%u hits=%u\n", STEPS, grow, shrink,
                bits_mask, hits);
    std::printf("bit-exact mismatches=%ld max_abs_diff=%.9g first_mismatch_step=%d\n", mismatches, maxdiff,
                first_step);

    // Gap sur NaN : les deux moteurs doivent oublier les traces courtes de la meme facon.
    orig_reset();
    eng.reset();
    float u[4] = {.1f, .2f, .3f, .4f};
    for (int t = 0; t < 10; t++) {
        orig_step(u);
        eng.step(u);
    }
    float nan_in[4] = {std::numeric_limits<float>::quiet_NaN(), .2f, .3f, .4f};
    orig_step(nan_in);
    eng.step(nan_in);
    const int nan_ok = orig_phase() == eng.orb.phase && orig_pulse() == eng.orb.pulse &&
                       orig_samples() == 0 && eng.orb.net[eng.orb.large].samples == 0;
    std::printf("NaN gap: %s (phase=%u pulse=%u samples=%u)\n", nan_ok ? "OK" : "FAIL", eng.orb.phase,
                eng.orb.pulse, eng.orb.net[eng.orb.large].samples);

    // Fuzz differentiel : 2000 pas pseudo-aleatoires (entrees 0..1, sauts de phase inclus).
    orig_reset();
    eng.reset();
    uint32_t rng = 0xc0ffee11u;
    for (int t = 0; t < 2000; t++) {
        rng = 1664525u * rng + 1013904223u;
        float u[4];
        for (int j = 0; j < 4; j++) {
            rng = 1664525u * rng + 1013904223u;
            u[j] = (rng >> 8) * (1.f / 16777216.f);
        }
        orig_step(u);
        eng.step(u);
        if (orig_phase() != eng.orb.phase || orig_large() != eng.orb.large || orig_pulse() != eng.orb.pulse ||
            orig_samples() != eng.orb.net[eng.orb.large].samples)
            mismatches++;
        float l = orig_loss();
        report(l, eng.orb.net[eng.orb.large].loss, 10000 + t, "fuzz loss");
        float r0[11], r1[11], p0[4], p1[4];
        unsigned char f0[25], f1[25];
        orig_rates(r0);
        std::memcpy(r1, eng.orb.net[eng.orb.large].rates, sizeof r1);
        orig_pred(p0);
        std::memcpy(p1, eng.orb.net[eng.orb.large].pred, sizeof p1);
        orig_fired(f0);
        std::memcpy(f1, eng.orb.fired[eng.orb.large], sizeof f1);
        for (int i = 0; i < 11; i++) report(r0[i], r1[i], 10000 + t, "fuzz rate");
        for (int i = 0; i < 4; i++) report(p0[i], p1[i], 10000 + t, "fuzz pred");
        if (std::memcmp(f0, f1, sizeof f0) != 0) mismatches++;
        const unsigned n = 100 + 100 * orig_large();
        for (unsigned i = 0; i < n; i++) {
            OrigCellView c;
            orig_cell(i, &c);
            const orbe::Cell &p = eng.orb.cells[100 * orig_large() + i];
            report(c.v, p.v, 10000 + t, "fuzz cell.v");
            report(c.a, p.a, 10000 + t, "fuzz cell.a");
            report(c.x, p.x, 10000 + t, "fuzz cell.x");
            report(c.y, p.y, 10000 + t, "fuzz cell.y");
            if (c.refractory != p.refractory || c.spike != p.spike || c.precision != p.precision ||
                c.stable != p.stable)
                mismatches++;
        }
    }
    std::printf("fuzz: 2000 steps done, mismatches=%ld\n", mismatches);

    const bool ok = mismatches == 0 && nan_ok && grow > 0 && shrink > 0 && bits_mask == 15 && hits > 0;
    std::printf("%s engine equivalence\n", ok ? "PASS" : "FAIL");
    return ok ? 0 : 1;
}
