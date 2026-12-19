// Hardware JEPA on the device: context encoder + predictor, and the "surprise" of each step:
// how far the target embedding of now lands from what the predictor said H steps ago.
// Weights come from jepa.py export (jepa_hw_weights.h). Same math as the torch modules:
// Enc = Linear(W*F,HD) -> GELU (exact erf, as torch) -> Linear(HD,D); Pred = z + MLP(z).
#pragma once
#include <math.h>
#include <string.h>
#include "jepa_hw_weights.h"

typedef struct {
    float win[HWJ_W][HWJ_F];   /* normalized samples, oldest first */
    float past[HWJ_H][HWJ_D];  /* predictions made 1..H steps ago (ring) */
    unsigned n, head;
    float surprise;            /* latent MSE after layer norm, as the training loss */
} HwJepa;

static inline float hwj_gelu(float x) { return .5f * x * (1 + erff(x * .70710678f)); }

static void hwj_linear(const float *w, const float *b, const float *x, float *y, int in, int out) {
    for (int o = 0; o < out; o++) {
        float s = b[o];
        for (int i = 0; i < in; i++) s += w[o * in + i] * x[i];
        y[o] = s;
    }
}

static void hwj_encode(const float *wa, const float *ba, const float *wb, const float *bb,
                       const float *x, float *z) {
    float h[HWJ_HD];
    hwj_linear(wa, ba, x, h, HWJ_W * HWJ_F, HWJ_HD);
    for (int i = 0; i < HWJ_HD; i++) h[i] = hwj_gelu(h[i]);
    hwj_linear(wb, bb, h, z, HWJ_HD, HWJ_D);
}

static void hwj_norm(const float *z, float *o) {
    float m = 0, v = 0;
    for (int i = 0; i < HWJ_D; i++) m += z[i];
    m /= HWJ_D;
    for (int i = 0; i < HWJ_D; i++) v += (z[i] - m) * (z[i] - m);
    v = 1 / sqrtf(v / HWJ_D + 1e-5f);
    for (int i = 0; i < HWJ_D; i++) o[i] = (z[i] - m) * v;
}

/* raw: one sample in log units (hw_probe.h order, without t). Returns 1 once surprise is valid. */
static int hwj_step(HwJepa *j, const float raw[HWJ_F], float zpred[HWJ_D]) {
    memmove(j->win[0], j->win[1], sizeof(j->win) - sizeof(j->win[0]));
    for (int f = 0; f < HWJ_F; f++) j->win[HWJ_W - 1][f] = (raw[f] - hwj_mu[f]) / hwj_sd[f];
    if (j->n < HWJ_W) { j->n++; if (j->n < HWJ_W) return 0; }
    float z[HWJ_D], zt[HWJ_D], h[HWJ_HD], d[HWJ_D];
    hwj_encode(hwj_enc_a_weight, hwj_enc_a_bias, hwj_enc_b_weight, hwj_enc_b_bias, &j->win[0][0], z);
    hwj_encode(hwj_tgt_a_weight, hwj_tgt_a_bias, hwj_tgt_b_weight, hwj_tgt_b_bias, &j->win[0][0], zt);
    hwj_linear(hwj_pred_a_weight, hwj_pred_a_bias, z, h, HWJ_D, HWJ_HD);
    for (int i = 0; i < HWJ_HD; i++) h[i] = hwj_gelu(h[i]);
    hwj_linear(hwj_pred_b_weight, hwj_pred_b_bias, h, d, HWJ_HD, HWJ_D);
    for (int i = 0; i < HWJ_D; i++) zpred[i] = z[i] + d[i];
    int ready = j->n >= HWJ_W + HWJ_H;
    if (ready) {   /* the prediction made H steps ago, against the target embedding of now */
        float a[HWJ_D], b[HWJ_D], s = 0;
        hwj_norm(j->past[j->head], a); hwj_norm(zt, b);
        for (int i = 0; i < HWJ_D; i++) s += (a[i] - b[i]) * (a[i] - b[i]);
        j->surprise = s / HWJ_D;
    } else j->n++;
    memcpy(j->past[j->head], zpred, sizeof(j->past[0]));
    j->head = (j->head + 1) % HWJ_H;
    return ready;
}
