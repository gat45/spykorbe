#include "lang_model.h"
#include "transformer_q8.h"
#include <string.h>

static float Kc[TR_L][TR_T][TR_D];
static float Vc[TR_L][TR_T][TR_D];
static int curpos = 0;

extern void transformer_step(int tok, float *logits);

esp_err_t lang_model_init(void) {
    memset(Kc, 0, sizeof(Kc));
    memset(Vc, 0, sizeof(Vc));
    curpos = 0;
    return ESP_OK;
}

void lang_model_reset(void) {
    memset(Kc, 0, sizeof(Kc));
    memset(Vc, 0, sizeof(Vc));
    curpos = 0;
}

int lang_model_generate(const int *prompt_ids, int n_prompt,
                       int *out_ids, int max_new) {
    if (curpos + n_prompt + max_new > TR_T) return -1;
    float logits[TR_VOCAB];
    for (int i = 0; i < n_prompt; i++) transformer_step(prompt_ids[i], logits);
    int n = 0;
    for (int i = 0; i < max_new && n < max_new; i++) {
        int best = 0;
        for (int v = 1; v < TR_VOCAB; v++)
            if (logits[v] > logits[best]) best = v;
        out_ids[n++] = best;
        transformer_step(best, logits);
        if (curpos >= TR_T) break;
    }
    return n;
}