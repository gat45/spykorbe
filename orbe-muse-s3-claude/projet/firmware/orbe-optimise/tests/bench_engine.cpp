// Banc d'essai hote : original C (poids deballes a chaque pas) vs portage C++
// (banques pre-deballees). Mesure indicative x86-64, pas une mesure ESP32.
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>

#include "../engine/orbe_engine.hpp"

extern "C" {
void orig_fill_inputs(float *out, int steps);
void orig_reset(void);
void orig_step(const float *u);
unsigned orig_phase(void);
unsigned orig_large(void);
float orig_loss(void);
void orig_rates(float out[11]);
}

static double bench_orig(const float (*in)[4], int steps, float *rates_out) {
    orig_reset();
    auto t0 = std::chrono::steady_clock::now();
    for (int i = 0; i < steps; i++) orig_step(in[i]);
    auto t1 = std::chrono::steady_clock::now();
    orig_rates(rates_out);
    return std::chrono::duration<double, std::nano>(t1 - t0).count() / steps;
}

static double bench_port(const float (*in)[4], int steps, float *rates_out, orbe::Engine &e) {
    e.reset();
    auto t0 = std::chrono::steady_clock::now();
    for (int i = 0; i < steps; i++) e.step(in[i]);
    auto t1 = std::chrono::steady_clock::now();
    std::memcpy(rates_out, e.orb.net[e.orb.large].rates, 11 * sizeof(float));
    return std::chrono::duration<double, std::nano>(t1 - t0).count() / steps;
}

int main() {
    enum { STEPS = 4096, REPEAT = 6 };
    static float in[STEPS][4];
    orig_fill_inputs(&in[0][0], STEPS);

    orbe::Engine e;
    float r_orig[11], r_port[11];
    // Chauffage
    bench_orig(in, STEPS, r_orig);
    bench_port(in, STEPS, r_port, e);
    if (std::memcmp(r_orig, r_port, sizeof r_orig) != 0) {
        std::printf("FAIL: rates differ between original and port before timing\n");
        return 1;
    }

    double best_orig = 1e30, best_port = 1e30;
    for (int r = 0; r < REPEAT; r++) {
        double a = bench_orig(in, STEPS, r_orig);
        double b = bench_port(in, STEPS, r_port, e);
        if (a < best_orig) best_orig = a;
        if (b < best_port) best_port = b;
    }
    if (std::memcmp(r_orig, r_port, sizeof r_orig) != 0) {
        std::printf("FAIL: rates differ after timing\n");
        return 1;
    }
    std::printf("host x86-64, %d pas x %d repetitions (meilleur temps)\n", STEPS, REPEAT);
    std::printf("original C (poids deballes a chaque pas) : %8.1f ns/pas\n", best_orig);
    std::printf("portage C++ (banques float pre-deballees) : %8.1f ns/pas\n", best_port);
    std::printf("ratio original/port = %.2fx (%.1f%% de temps en moins)\n", best_orig / best_port,
                100.0 * (1.0 - best_port / best_orig));
    std::printf("etat final identique : phase=%u large=%u loss=%.9g\n", e.orb.phase, e.orb.large,
                e.orb.net[e.orb.large].loss);
    return 0;
}
