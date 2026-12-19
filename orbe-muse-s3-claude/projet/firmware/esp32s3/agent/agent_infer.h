/* The on-board Orbe agent: minGRU tool caller (train_agent.py), grammar-constrained decoding.
 * orba_decide(x) reads the situation (ORBA_NF numbers, already scaled) and returns an action id:
 *   0 rien, 1 orb.cells=25, 2 =50, 3 =100, 4 =auto, 5 orb.gov=lean, 6 =normal, 7 =auto
 * No allocation; about 3 KB of stack-free float math per token, 3-4 tokens per decision. */
#pragma once
#include <math.h>
#include "agent_weights.h"

static const char *const ORBA_ACTIONS[8] = {"rien", "orb.cells=25", "orb.cells=50", "orb.cells=100",
                                            "orb.cells=auto", "orb.gov=lean", "orb.gov=normal", "orb.gov=auto"};

static inline void orba_linear(const float *w, const float *b, const float *x, int in, int out, float *y) {
    for (int o = 0; o < out; o++) {
        float s = b[o];
        for (int i = 0; i < in; i++) s += w[o * in + i] * x[i];
        y[o] = s;
    }
}

static inline int orba_decide(const float *x) {
    /* grammar: <bos>0 -> rien2 | cells=3 | gov=4 ; cells= -> 25 50 100 auto ; gov= -> lean normal auto */
    static const signed char next[11][5] = {{2, 3, 4, -1}, {-1}, {1, -1}, {5, 6, 7, 8, -1}, {9, 10, 8, -1},
                                            {1, -1}, {1, -1}, {1, -1}, {1, -1}, {1, -1}, {1, -1}};
    float ctx[ORBA_H], h[ORBA_H] = {0}, u[ORBA_H], z[ORBA_H], c[ORBA_H], th[ORBA_H], lg[ORBA_V];
    orba_linear(orba_ctx_weight, orba_ctx_bias, x, ORBA_NF, ORBA_H, ctx);
    int toks[4] = {0}, n = 1;
    while (n < 4 && toks[n - 1] != 1) {
        int t = toks[n - 1];
        for (int k = 0; k < ORBA_H; k++) u[k] = orba_emb_weight[t * ORBA_H + k] + ctx[k];
        orba_linear(orba_z_weight, orba_z_bias, u, ORBA_H, ORBA_H, z);
        orba_linear(orba_c_weight, orba_c_bias, u, ORBA_H, ORBA_H, c);
        for (int k = 0; k < ORBA_H; k++) {
            float g = 1.f / (1.f + expf(-z[k]));
            h[k] = (1 - g) * h[k] + g * c[k];
            th[k] = tanhf(h[k]);
        }
        orba_linear(orba_out_weight, orba_out_bias, th, ORBA_H, ORBA_V, lg);
        int best = -1;
        for (int j = 0; j < 5 && next[t][j] >= 0; j++)
            if (best < 0 || lg[next[t][j]] > lg[best]) best = next[t][j];
        toks[n++] = best;
    }
    if (toks[1] == 2) return 0;
    if (toks[1] == 3) return toks[2] == 5 ? 1 : toks[2] == 6 ? 2 : toks[2] == 7 ? 3 : 4;
    return toks[2] == 9 ? 5 : toks[2] == 10 ? 6 : 7;
}
