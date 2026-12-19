/* Verification de l'inference C du MLP par octet quantifie Q8.
 * Compare l'argmax C aux attendus Python Q8 et le logit max avec tolerance.
 * Compilation : cc -O2 -I artifacts/c tests/c/mlp_c_test.c -lm -o mlp_c_test
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "mlp_byte_q8.h"
#include "mlp_vectors.h"

static float sigmoidf_(float x) { return 1.0f / (1.0f + expf(-x)); }

int main(void) {
    int ok_argmax = 0;
    float max_err = 0.0f;
    for (int n = 0; n < MLP_NVECTORS; n++) {
        float x[MLP_EMB * MLP_CTX];
        float h[MLP_HID];
        float logits[MLP_VOCAB];
        for (int k = 0; k < MLP_CTX; k++) {
            int byte = MLP_TEST_CTX[n * MLP_CTX + k];
            for (int e = 0; e < MLP_EMB; e++)
                x[k * MLP_EMB + e] = (float)MLP_E[byte * MLP_EMB + e] * MLP_SCALE_E;
        }
        for (int j = 0; j < MLP_HID; j++) {
            float acc = 0.0f;
            for (int k = 0; k < MLP_EMB * MLP_CTX; k++)
                acc += x[k] * ((float)MLP_W[k * MLP_HID + j] * MLP_SCALE_W);
            h[j] = tanhf(acc);
        }
        int best = 0;
        float bestv = -1e30f;
        for (int v = 0; v < MLP_VOCAB; v++) {
            float acc = 0.0f;
            for (int j = 0; j < MLP_HID; j++)
                acc += h[j] * ((float)MLP_V[j * MLP_VOCAB + v] * MLP_SCALE_V);
            logits[v] = acc;
            if (acc > bestv) { bestv = acc; best = v; }
        }
        if (best != (int)MLP_TEST_EXPECTED[n]) {
            printf("MISMATCH vecteur %d : C=%d attendu=%d\n", n, best, (int)MLP_TEST_EXPECTED[n]);
            return 1;
        }
        ok_argmax++;
        float err = fabsf(bestv - MLP_TEST_TOP[n]);
        if (err > max_err) max_err = err;
        if (err > 1e-3f) {
            printf("ECART logit vecteur %d : C=%.6f attendu=%.6f\n", n, bestv, MLP_TEST_TOP[n]);
            return 1;
        }
    }
    printf("MLP C ok : %d/%d argmax, ecart logit max=%.6g\n", ok_argmax, MLP_NVECTORS, max_err);
    return 0;
}
