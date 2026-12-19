// Enveloppe C autour du moteur d'origine (cortex.h) pour la comparaison hote.
// L'original n'est pas modifie ; ce fichier vit dans le dossier de portage.
#include "../../esp32s3/avatar/cortex.h"

#include <string.h>

static Orb g_orig;

typedef struct {
    float v, a, x, y;
    unsigned char refractory, spike, precision, stable;
} OrigCellView;

// Sequence d'entree deterministe de check.c (calculee en C pour les deux moteurs).
void orig_fill_inputs(float *out, int steps) {
    unsigned rng = 7201;
    for (int t = 0; t < steps; t++) {
        float u[4];
        for (int j = 0; j < 4; j++) u[j] = .5f + .45f * sinf(t * .1f * (j + 1));
        if (t >= 2048) {
            int mode = t / 40 % 4;
            rng = 1664525u * rng + 1013904223u;
            u[0] = (rng >> 8) * (1.f / 16777216) * (mode % 2 ? 1 : .03f);
            u[1] = (t % 73 == 0);
            u[2] = (mode == 2);
            u[3] = (mode + 2) / 7.f;
        }
        memcpy(out + 4 * t, u, 4 * sizeof(float));
    }
}

void orig_reset(void) { memset(&g_orig, 0, sizeof g_orig); }
void orig_step(const float *u) { orb_step(&g_orig, u); }
void orig_gap(void) { orb_gap(&g_orig); }
unsigned orig_phase(void) { return g_orig.phase; }
unsigned orig_large(void) { return g_orig.large; }
unsigned orig_pulse(void) { return g_orig.pulse; }
unsigned orig_samples(void) { return g_orig.net[g_orig.large].samples; }
unsigned orig_sizeof_orb(void) { return (unsigned)sizeof(Orb); }
float orig_loss(void) { return g_orig.net[g_orig.large].loss; }

void orig_rates(float out[11]) {
    memcpy(out, g_orig.net[g_orig.large].rates, 11 * sizeof(float));
}
void orig_pred(float out[4]) {
    memcpy(out, g_orig.net[g_orig.large].pred, 4 * sizeof(float));
}
void orig_fired(unsigned char out[25]) {
    memcpy(out, g_orig.fired[g_orig.large], 25);
}
int orig_cell(unsigned i, OrigCellView *out) {
    unsigned n = 100 + 100 * g_orig.large;
    if (i >= n) return 0;
    const OrbCell *c = &g_orig.cells[100 * g_orig.large + i];
    out->v = c->v;
    out->a = c->a;
    out->x = c->x;
    out->y = c->y;
    out->refractory = c->refractory;
    out->spike = c->spike;
    out->precision = c->precision;
    out->stable = c->stable;
    return 1;
}
