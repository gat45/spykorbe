#pragma once
#include <stddef.h>
#include <esp_err.h>

esp_err_t lang_model_init(void);
int lang_model_generate(const int *prompt_ids, int n_prompt,
                       int *out_ids, int max_new);
void lang_model_reset(void);