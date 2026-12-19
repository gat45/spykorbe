#pragma once
#include <math.h>
#include <stdbool.h>

/* Garde de finitude (port de finite_guard.py). */
static inline bool is_finite(float x) { return (x == x) && (x != INFINITY) && (x != -INFINITY); }

static inline bool all_finite(const float *x, int n) {
    for (int i = 0; i < n; i++) if (!is_finite(x[i])) return false;
    return true;
}

static inline void sanitize_inputs(float *x, int n) {
    for (int i = 0; i < n; i++) if (!is_finite(x[i])) x[i] = 0.0f;
}

static inline bool assert_finite_weights(const float *w, int n, float bound) {
    for (int i = 0; i < n; i++) {
        if (!is_finite(w[i])) return false;
        if (fabsf(w[i]) > bound) return false;
    }
    return true;
}