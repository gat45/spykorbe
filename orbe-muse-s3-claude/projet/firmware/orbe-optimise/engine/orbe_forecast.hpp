// Portage C++ de forecast.h (prediction des niveaux de ressources).
#pragma once

#include <cstring>
#include "orbe_engine.hpp"

namespace orbe {

struct Forecast {
    float w[3][19];
    float x[19];
    float prev[3];
    float next[3];
    float loss[3];
    float hold[3];
    unsigned ready;
    unsigned samples;

    void step(const float pose[4], const float rates[11], const float now[3]) {
        float norm = .02f;
        for (int i = 0; i < 19; i++) norm += x[i] * x[i];
        if (ready) {
            for (int j = 0; j < 3; j++) {
                float e = now[j] - next[j], d = now[j] - prev[j];
                loss[j] += e * e;
                hold[j] += d * d;
                for (int i = 0; i < 19; i++) w[j][i] += .12f * e * x[i] / norm;
            }
            samples++;
        }
        x[0] = .1f;
        std::memcpy(x + 1, rates, 11 * sizeof(float));
        std::memcpy(x + 12, pose, 4 * sizeof(float));
        for (int j = 0; j < 3; j++) x[16 + j] = ready ? now[j] - prev[j] : 0;
        for (int j = 0; j < 3; j++) {
            float change = 0;
            for (int i = 0; i < 19; i++) change += w[j][i] * x[i];
            next[j] = clip(now[j] + change);
            prev[j] = now[j];
        }
        ready = 1;
    }
};

} // namespace orbe
