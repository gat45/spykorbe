// Portage C++ du moteur impulsionnel (cortex.h) et du budget (orb_budget.h).
//
// Optimisation principale par rapport a l'original C :
//   l'original deballe les poids quantifies (2/4/8/16 bits) a chaque courant
//   de cellule, a chaque pas. Ici les quatre banques sont deballees une seule
//   fois en float (4 x 1800 = 7200 floats, 28,8 Ko) ; les valeurs sont
//   strictement celles de orb_weight(), donc les resultats sont identiques.
//
// Chemin par defaut : ORB_D = 16 (LMS normalise), identique a ORB_RLS38=0.
#pragma once

#include <cmath>
#include <cstdint>
#include <cstring>

#include "orbe_model.h"
#include "orbe_world.hpp"

namespace orbe {

enum {
    ORBE_D = 16,
    ORBE_CELLS = 300,
    ORBE_INPUTS = 4,
    ORBE_BANKS = 4,
    ORBE_WEIGHTS = 1800, // 200 cellules x 4 entrees (0..799) + 1000 liens recurrents (800..1799)
};

struct Cell {
    float v, a, x, y;
    uint8_t refractory, spike, precision, stable;
};

struct Net {
    float rates[11];
    float feature[ORBE_D];
    float pred[4];
    float w[4][ORBE_D];
    float loss;
    float last[4];
    float trend[4];
    float mean[4];
    float residual[4];
    float error[4][5];
    float recall[4];
    uint8_t history[16][4];
    uint8_t cursor;
    uint8_t length;
    unsigned samples;
};

struct Orb {
    Net net[2];
    Cell cells[ORBE_CELLS];
    unsigned phase;
    unsigned large;
    unsigned pulse;
    uint8_t fired[2][25];
};

struct Budget {
    bool limited;
    bool resume_large;
    uint32_t last_busy;
};

inline float clip(float x) {
    return !std::isfinite(x) || x < 0 ? 0 : x > 1 ? 1 : x;
}

// Meme expression que orb_weight() de cortex.h.
inline float unpack_weight(unsigned k, unsigned p) {
    static const uint16_t *const bank[ORBE_BANKS] = {orb_q2, orb_q4, orb_q8, orb_q16};
    static const float scale[ORBE_BANKS] = {ORB_SCALE, ORB_SCALE / 7, ORB_SCALE / 127, ORB_SCALE / 32767};
    unsigned bits = 2u << p;
    int sign = 1 << (bits - 1);
    unsigned bit = k * bits;
    int q = (bank[p][bit >> 4] >> (bit & 15)) & (2 * sign - 1);
    return (float)((q ^ sign) - sign) * (p == 0 && k >= 800 ? ORB_REC2 : scale[p]);
}

class Engine {
public:
    Orb orb;
    Budget budget;

    Engine() { reset(); }

    // Zero l'etat et deballe les quatre banques de poids.
    void reset() {
        std::memset(&orb, 0, sizeof(orb));
        budget = Budget{};
        for (unsigned p = 0; p < ORBE_BANKS; p++)
            for (unsigned k = 0; k < ORBE_WEIGHTS; k++)
                weights_[p][k] = unpack_weight(k, p);
    }

    const float *bank(unsigned p) const { return weights_[p]; }

    float current(unsigned i, unsigned p, const float *u, const uint8_t *prev) const {
        const float *w = weights_[p];
        float x = 0;
        const unsigned base = i * 4;
        for (unsigned j = 0; j < 4; j++) x += u[j] * w[base + j];
        for (unsigned k = orb_offset[i]; k < orb_offset[i + 1]; k++)
            if (prev[orb_source[k]]) x += w[800 + k];
        return x;
    }

    void run(unsigned large, const float *u) {
        Net *net = &orb.net[large];
        Cell *cell = orb.cells + 100 * large;
        const unsigned n = 100 + 100 * large;
        std::memset(orb.fired[large], 0, sizeof(orb.fired[large]));
        unsigned count[11] = {0}, hits[11] = {0};
        uint8_t prev[200] = {0};
        for (unsigned i = 0; i < n; i++) count[orb_face[i]]++;
        for (unsigned t = 0; t < 5; t++) {
            for (unsigned i = 0; i < n; i++) prev[i] = cell[i].spike;
            for (unsigned i = 0; i < n; i++) {
                Cell *z = &cell[i];
                const unsigned kind = orb_kind[i];
                float base = orb_decay[i] * .01f * z->v;
                if (kind == 2) {
                    z->x = .72f * z->x + .24f * prev[i];
                    z->y = .96f * z->y - .07f * prev[i];
                    base += z->x + z->y;
                } else if (kind == 3) {
                    base = .83091f * z->v - .37106f * z->x;
                    z->x = .37106f * z->v + .83091f * z->x;
                }
                z->a *= .95f;
                float threshold = 1 + z->a;
                float v = base + current(i, z->precision, u, prev);
                // Une cellule sur cinq est sondee par tick contre la banque INT16.
                if (i % 5 == t && !z->refractory) {
                    float ref = z->precision == 3 ? v : base + current(i, 3, u, prev);
                    float tol = .002f + .12f * std::fabs(ref - threshold);
                    if (std::fabs(ref - v) > tol || (ref >= threshold) != (v >= threshold)) {
                        if (z->precision < 3) z->precision++;
                        z->stable = 0;
                        v = ref;
                    } else if (z->precision && ++z->stable >= 8) {
                        float trial = base + current(i, z->precision - 1, u, prev);
                        if (std::fabs(ref - trial) < tol * .5f && (trial >= threshold) == (ref >= threshold))
                            z->precision--;
                        z->stable = 0;
                    }
                }
                z->spike = !z->refractory && v >= threshold;
                z->v = (z->spike || z->refractory) ? 0 : std::fmax(-8.f, std::fmin(8.f, v));
                if (z->refractory) z->refractory--;
                if (z->spike) {
                    orb.fired[large][i >> 3] |= (uint8_t)(1u << (i & 7));
                    z->refractory = 2;
                    if (kind == 1) z->a += .2f;
                    hits[orb_face[i]]++;
                }
            }
        }
        // Evalue uniquement les previsions emises avant cette observation.
        float delta[4];
        float norm = .05f;
        for (int k = 0; k < 16; k++) norm += net->feature[k] * net->feature[k];
        float eta = .16f / norm;
        for (int j = 0; j < 4; j++) {
            delta[j] = net->samples ? u[j] - net->last[j] : 0;
            if (!net->samples) {
                net->mean[j] = u[j];
                continue;
            }
            float e = u[j] - net->pred[j];
            net->loss += e * e;
            float prior[] = {net->last[j], net->trend[j], net->mean[j],
                             clip(net->last[j] + net->residual[j]), net->recall[j]};
            for (int k = 0; k < 5; k++) {
                float d = u[j] - prior[k];
                net->error[j][k] += .04f * (d * d - net->error[j][k]);
            }
            float correction = eta * (delta[j] - net->residual[j]);
            for (int k = 0; k < 16; k++) net->w[j][k] += correction * net->feature[k];
            net->mean[j] += .06f * (u[j] - net->mean[j]);
        }
        // Rappel du successeur connu de la derniere paire correspondante.
        uint8_t key[4];
        for (int j = 0; j < 4; j++) key[j] = (uint8_t)(clip(u[j]) * 255 + .5f);
        int match = -1;
        int pos = net->cursor;
        for (int age = 2; age < net->length; age++) {
            int k = (pos + 16 - age) & 15;
            if (!std::memcmp(key, net->history[k], 4) &&
                !std::memcmp(net->history[(pos + 15) & 15], net->history[(k + 15) & 15], 4)) {
                match = (k + 1) & 15;
                break;
            }
        }
        std::memcpy(net->history[pos], key, 4);
        net->cursor = (uint8_t)((pos + 1) & 15);
        if (net->length < 16) net->length++;
        net->feature[0] = .1f;
        for (int f = 0; f < 11; f++)
            net->feature[f + 1] = net->rates[f] = (float)hits[f] / (5 * count[f]);
        for (int j = 0; j < 4; j++)
            net->feature[12 + j] = delta[j] + .25f * net->residual[j];
        for (int j = 0; j < 4; j++) {
            float sum = 0;
            for (int k = 0; k < ORBE_D; k++) sum += net->feature[k] * net->w[j][k];
            net->residual[j] = std::fmax(-1.f, std::fmin(1.f, sum));
            net->last[j] = u[j];
            net->trend[j] = clip(u[j] + delta[j]);
            net->recall[j] = match < 0 ? u[j] : net->history[match][j] * (1.f / 255);
            float next[] = {u[j], net->trend[j], net->mean[j], clip(u[j] + sum), net->recall[j]};
            int best = 0;
            for (int k = 1; k < 5; k++)
                if (net->error[j][k] < net->error[j][best]) best = k;
            net->pred[j] = next[best];
        }
        net->samples = 1;
    }

    // N'inferer jamais une transition a travers une pause.
    void gap() {
        Net *net = &orb.net[orb.large];
        std::memset(orb.cells, 0, sizeof(orb.cells));
        std::memset(net->error, 0, sizeof(net->error));
        std::memset(net->residual, 0, sizeof(net->residual));
        std::memset(net->history, 0, sizeof(net->history));
        net->cursor = net->length = 0;
        net->samples = 0;
        net->loss = 0;
        orb.phase = orb.pulse = 0;
    }

    void step(const float *u) {
        float input[4];
        for (unsigned j = 0; j < 4; j++) {
            if (!std::isfinite(u[j])) {
                gap();
                return;
            }
            input[j] = clip(u[j]);
        }
        u = input;
        if (orb.pulse) orb.pulse--;
        const unsigned other = 1 - orb.large;
        // Cloner avant que l'une ou l'autre population ne consomme le warm-up.
        if (orb.phase == 88) {
            orb.net[other] = orb.net[orb.large];
            std::memcpy(orb.cells + 100 * other, orb.cells + 100 * orb.large, 100 * sizeof(Cell));
            if (other) std::memset(orb.cells + 200, 0, 100 * sizeof(Cell));
        }
        run(orb.large, u);
        if (orb.phase >= 88) run(other, u);
        if (orb.phase == 95) orb.net[0].loss = orb.net[1].loss = 0;
        if (++orb.phase == 128) {
            float small = orb.net[0].loss, big = orb.net[1].loss;
            if (!orb.large && big < small * .98f) {
                orb.large = 1;
                orb.pulse = 8;
            } else if (orb.large && small <= big * 1.005f) {
                orb.large = 0;
            }
            orb.phase = 0;
        }
    }

    // --- orb_budget.h -----------------------------------------------------
    void select(unsigned large) {
        if (orb.large != large) {
            orb.net[large] = orb.net[orb.large];
            std::memcpy(orb.cells + 100 * large, orb.cells + 100 * orb.large, 100 * sizeof(Cell));
            if (large) {
                // Pas d'anciens spikes apres une longue pause ; on garde la precision.
                for (unsigned i = 200; i < ORBE_CELLS; ++i) {
                    Cell c = {};
                    c.precision = orb.cells[i].precision;
                    orb.cells[i] = c;
                }
            }
            orb.large = large;
        }
        orb.phase = orb.pulse = 0;
        orb.net[large].loss = 0;
    }

    void budget_step(const float *u, uint32_t now_ms, bool busy) {
        if (busy) {
            budget.last_busy = now_ms;
            if (!budget.limited) {
                budget.limited = true;
                budget.resume_large = orb.large != 0;
                select(0);
            }
        }
        if (budget.limited && now_ms - budget.last_busy >= WM_HORIZON_MS) {
            select(budget.resume_large ? 1u : 0u);
            budget.limited = false;
        }
        // Jeter une comparaison partielle ; l'apprentissage continue dans le reseau actif.
        if (budget.limited) orb.phase = 0;
        step(u);
    }

    static bool anticipates_audio(const WorldPrediction *p) {
        if (p->support < WM_WARMUP || p->votes * 2 <= p->support) return false;
        switch (p->next) {
        case WM_LISTEN: case WM_THINK: case WM_SPEAK: case WM_TRANSFER:
        case WM_CALL_LISTEN: case WM_CALL_THINK: case WM_CALL_SPEAK: case WM_CALL_OTHER:
            return true;
        default:
            return false;
        }
    }

private:
    alignas(64) float weights_[ORBE_BANKS][ORBE_WEIGHTS];
};

} // namespace orbe
