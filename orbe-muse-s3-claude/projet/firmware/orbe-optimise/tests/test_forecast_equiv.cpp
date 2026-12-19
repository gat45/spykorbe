// Equivalence bit a bit du predicteur de ressources : forecast.h (C) vs orbe_forecast.hpp.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>

#include "../engine/orbe_forecast.hpp"

extern "C" {
void orig_forecast_reset(void);
void orig_forecast_step(const float pose[4], const float rates[11], const float now[3]);
unsigned orig_forecast_sizeof(void);
void orig_forecast_copy(void *dst);
}

struct OrigForecastView {
    float w[3][19], x[19], prev[3], next[3], loss[3], hold[3];
    unsigned ready, samples;
};

int main(void) {
    if (orig_forecast_sizeof() != sizeof(orbe::Forecast) || sizeof(OrigForecastView) != sizeof(orbe::Forecast)) {
        std::printf("FAIL sizeof Forecast orig=%u view=%zu port=%zu\n", orig_forecast_sizeof(),
                    sizeof(OrigForecastView), sizeof(orbe::Forecast));
        return 1;
    }
    orig_forecast_reset();
    orbe::Forecast f{};
    uint32_t rng = 0x1234567u;
    auto rnd = [&]() {
        rng = 1664525u * rng + 1013904223u;
        return (float)(rng >> 8) * (1.f / 16777216.f);
    };
    long mismatches = 0;
    float maxdiff = 0;
    // 4096 pas : entrees pseudo-aleatoires, plus quelques pas extremes (0, 1, >1).
    for (int t = 0; t < 4096; t++) {
        float pose[4], rates[11], now[3];
        for (int j = 0; j < 4; j++) pose[j] = rnd();
        for (int j = 0; j < 11; j++) rates[j] = rnd();
        for (int j = 0; j < 3; j++) now[j] = rnd();
        if (t % 97 == 0) {
            for (int j = 0; j < 4; j++) pose[j] = (j & 1) ? 1.0f : 0.0f;
            for (int j = 0; j < 11; j++) rates[j] = (float)j / 10.f;
            now[0] = 1.5f;
            now[1] = -0.25f;
            now[2] = 0.5f;
        }
        orig_forecast_step(pose, rates, now);
        f.step(pose, rates, now);
        OrigForecastView o;
        orig_forecast_copy(&o);
        if (std::memcmp(&o, &f, sizeof f) != 0) {
            mismatches++;
            if (mismatches <= 3) std::printf("mismatch step %d\n", t);
        }
        float d = std::fabs(o.next[0] - f.next[0]);
        if (d > maxdiff) maxdiff = d;
    }
    std::printf("steps=4096 samples=%u ready=%u loss0=%.9g\n", f.samples, f.ready, f.loss[0]);
    std::printf("bit-exact mismatches=%ld max_abs_diff=%.9g\n", mismatches, maxdiff);
    // Le premier pas initialise x/prev sans compter d'echantillon : 4096 - 1.
    const bool ok = mismatches == 0 && f.ready == 1 && f.samples == 4095;
    std::printf("%s forecast equivalence\n", ok ? "PASS" : "FAIL");
    return ok ? 0 : 1;
}
