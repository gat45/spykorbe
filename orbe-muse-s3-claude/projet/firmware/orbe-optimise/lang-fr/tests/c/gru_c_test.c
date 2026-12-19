/* Verification de l'inference C du GRU BPE quantifie Q8.
 * Compilation : cc -O2 -I artifacts/c tests/c/gru_c_test.c -lm -o gru_c_test
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "gru_q8.h"
#include "gru_vectors.h"

static float sigm(float x) { return 1.0f / (1.0f + expf(-x)); }

static void step(int tok, float *h, float *logits) {
    float x[GRU_EMB];
    float z[GRU_HID], r[GRU_HID], n[GRU_HID];
    for (int i = 0; i < GRU_EMB; i++) x[i] = (float)GRU_E[tok * GRU_EMB + i] * GRU_SCALE_E;
    for (int j = 0; j < GRU_HID; j++) {
        float az = GRU_bz[j] * GRU_SCALE_bz;
        float ar = GRU_br[j] * GRU_SCALE_br;
        for (int i = 0; i < GRU_EMB; i++) {
            az += x[i] * ((float)GRU_Wz[i * GRU_HID + j] * GRU_SCALE_Wz);
            ar += x[i] * ((float)GRU_Wr[i * GRU_HID + j] * GRU_SCALE_Wr);
        }
        for (int k = 0; k < GRU_HID; k++) {
            az += h[k] * ((float)GRU_Uz[k * GRU_HID + j] * GRU_SCALE_Uz);
            ar += h[k] * ((float)GRU_Ur[k * GRU_HID + j] * GRU_SCALE_Ur);
        }
        z[j] = sigm(az);
        r[j] = sigm(ar);
    }
    for (int j = 0; j < GRU_HID; j++) {
        float an = GRU_bn[j] * GRU_SCALE_bn;
        for (int i = 0; i < GRU_EMB; i++)
            an += x[i] * ((float)GRU_Wn[i * GRU_HID + j] * GRU_SCALE_Wn);
        for (int k = 0; k < GRU_HID; k++)
            an += (r[k] * h[k]) * ((float)GRU_Un[k * GRU_HID + j] * GRU_SCALE_Un);
        n[j] = tanhf(an);
    }
    for (int j = 0; j < GRU_HID; j++) h[j] = (1.0f - z[j]) * h[j] + z[j] * n[j];
    for (int v = 0; v < GRU_VOCAB; v++) {
        float acc = GRU_bo[v] * GRU_SCALE_bo;
        for (int j = 0; j < GRU_HID; j++)
            acc += h[j] * ((float)GRU_Wo[j * GRU_VOCAB + v] * GRU_SCALE_Wo);
        logits[v] = acc;
    }
}

int main(void) {
    float h[GRU_HID], logits[GRU_VOCAB];
    for (int j = 0; j < GRU_HID; j++) h[j] = 0.0f;
    int ok = 0;
    float max_err = 0.0f;
    for (int t = 0; t < GRU_NTOK; t++) {
        step(GRU_TEST_INPUT[t], h, logits);
        int best = 0;
        for (int v = 1; v < GRU_VOCAB; v++) if (logits[v] > logits[best]) best = v;
        if (best != GRU_TEST_EXPECTED_NEXT[t]) {
            printf("MISMATCH pas %d : C=%d attendu=%d\n", t, best, GRU_TEST_EXPECTED_NEXT[t]);
            return 1;
        }
        ok++;
    }
    for (int v = 0; v < GRU_VOCAB; v++) {
        float err = fabsf(logits[v] - GRU_TEST_PROBE_LOGITS[v]);
        if (err > max_err) max_err = err;
    }
    if (max_err > 2e-3f) {
        printf("ECART logits finaux max=%g\n", max_err);
        return 1;
    }
    printf("GRU C ok : %d/%d tokens, ecart logit final max=%.6g\n", ok, GRU_NTOK, max_err);
    return 0;
}
