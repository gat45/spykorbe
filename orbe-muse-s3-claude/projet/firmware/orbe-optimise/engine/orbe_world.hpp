// Portage C++ du modele de monde (orb_world.h) - memes types, memes operations.
// Aucune allocation dynamique ; toutes les fonctions sont inline.
#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace orbe {

enum {
    WM_RAM = 0,
    WM_DMA_BLOCK = 1,
    WM_PSRAM = 2,
    WM_PS_BLOCK = 3,
    WM_COMPUTE = 4,
    WM_DIMS = 5,
};

enum {
    WM_BOOT = 0,
    WM_IDLE,
    WM_LISTEN,
    WM_THINK,
    WM_SPEAK,
    WM_ERROR,
    WM_OFF,
    WM_SCAN,
    WM_TRANSFER,
    WM_CALL_LISTEN,
    WM_CALL_THINK,
    WM_CALL_SPEAK,
    WM_CALL_OTHER,
    WM_PHASES,
};

enum {
    WM_HORIZON_MS = 1000,
    WM_GAP_MS = 500,
    WM_HISTORY = 16,
    WM_WARMUP = 8,
};

struct WorldRow {
    float demand[WM_DIMS];
    float advantage[WM_DIMS];
    uint16_t transitions[WM_PHASES];
    uint16_t count;
};

struct WorldMemory {
    uint32_t version;
    WorldRow rows[WM_PHASES];
    uint32_t checksum;
};

struct WorldSample {
    uint32_t ms;
    uint32_t value[WM_DIMS];
    unsigned phase;
};

struct WorldPending {
    WorldSample from;
    float candidate[WM_DIMS];
    uint32_t worst[WM_DIMS];
    unsigned used;
    unsigned next;
};

struct OrbWorld {
    WorldMemory memory;
    WorldPending pending[WM_HISTORY];
    unsigned head;
    unsigned size;
    unsigned scored;
    unsigned hits;
    unsigned baseline_hits;
    unsigned gaps;
    uint32_t last_ms;
    float model_abs[WM_DIMS];
    float baseline_abs[WM_DIMS];
};

struct WorldPrediction {
    uint32_t expected[WM_DIMS];
    unsigned next;
    unsigned used;
    unsigned support;
    unsigned votes;
};

inline uint32_t world_checksum(const WorldMemory *m) {
    const unsigned char *p = reinterpret_cast<const unsigned char *>(m);
    uint32_t h = 2166136261u;
    for (size_t i = 0; i < offsetof(WorldMemory, checksum); i++)
        h = (h ^ p[i]) * 16777619u;
    return h;
}

#define ORBE_WORLD_SCHEMA 0x574d0101u

inline int world_valid(const WorldMemory *m) {
    if (m->version != ORBE_WORLD_SCHEMA || m->checksum != world_checksum(m)) return 0;
    for (unsigned i = 0; i < WM_PHASES; i++) {
        const WorldRow *r = &m->rows[i];
        unsigned count = 0;
        for (unsigned j = 0; j < WM_PHASES; j++) count += r->transitions[j];
        if (count != r->count || count > 4096) return 0;
        for (unsigned j = 0; j < WM_DIMS; j++)
            if (!std::isfinite(r->demand[j]) || r->demand[j] < 0 || r->demand[j] > 16777216.f ||
                !std::isfinite(r->advantage[j]) || std::fabs(r->advantage[j]) > 16777216.f)
                return 0;
    }
    return 1;
}

inline void world_learn(OrbWorld *w, const WorldPending *p, unsigned to) {
    WorldRow *r = &w->memory.rows[p->from.phase];
    if (r->count >= 4096) {
        r->count = 0;
        for (unsigned i = 0; i < WM_PHASES; i++) {
            r->transitions[i] /= 2;
            r->count += r->transitions[i];
        }
    }
    r->transitions[to]++;
    r->count++;
    w->scored++;
    w->hits += p->next == to;
    w->baseline_hits += p->from.phase == to;
    float eta = 1.f / (float)(r->count < 32 ? r->count : 32);
    for (unsigned j = 0; j < WM_DIMS; j++) {
        float actual = (float)p->worst[j];
        float err = std::fabs(actual - p->candidate[j]);
        w->model_abs[j] += (p->used & (1u << j)) ? err : actual;
        w->baseline_abs[j] += actual;
        r->advantage[j] += eta * (actual - err - r->advantage[j]);
        r->demand[j] += eta * (actual - r->demand[j]);
    }
}

inline WorldPrediction world_step(OrbWorld *w, const WorldSample *s) {
    WorldPrediction result = {};
    if (s->phase >= WM_PHASES) return result;
    if (w->size && s->ms - w->last_ms > WM_GAP_MS) {
        w->head = w->size = 0; // pas d'apprentissage a travers une pause
        w->gaps++;
    }
    w->last_ms = s->ms;
    for (unsigned i = 0; i < w->size; i++) {
        WorldPending *p = &w->pending[(w->head + i) % WM_HISTORY];
        for (unsigned j = 0; j < WM_DIMS; j++) {
            uint32_t a = p->from.value[j], b = s->value[j];
            uint32_t d = j == WM_COMPUTE ? (b > a ? b - a : 0) : (a > b ? a - b : 0);
            if (d > p->worst[j]) p->worst[j] = d;
        }
    }
    while (w->size && s->ms - w->pending[w->head].from.ms >= WM_HORIZON_MS) {
        world_learn(w, &w->pending[w->head], s->phase);
        w->head = (w->head + 1) % WM_HISTORY;
        w->size--;
    }
    const WorldRow *r = &w->memory.rows[s->phase];
    result.next = s->phase;
    result.support = r->count;
    if (r->count >= WM_WARMUP) {
        for (unsigned i = 0; i < WM_PHASES; i++)
            if (r->transitions[i] > r->transitions[result.next]) result.next = i;
    }
    result.votes = r->transitions[result.next];
    for (unsigned j = 0; j < WM_DIMS; j++) {
        uint32_t v = s->value[j];
        if (r->count >= WM_WARMUP && r->advantage[j] > 0) {
            uint32_t d = (uint32_t)(r->demand[j] + .5f);
            result.used |= 1u << j;
            v = j == WM_COMPUTE ? v + d : (d < v ? v - d : 0);
        }
        result.expected[j] = v;
    }
    if (w->size < WM_HISTORY) {
        WorldPending *p = &w->pending[(w->head + w->size++) % WM_HISTORY];
        p->from = *s;
        p->used = result.used;
        p->next = result.next;
        std::memcpy(p->candidate, r->demand, sizeof(p->candidate));
        std::memset(p->worst, 0, sizeof(p->worst));
    }
    return result;
}

// Ne bloque jamais Muse. Seule une maintenance Orbe optionnelle peut etre differee.
inline int world_defer(unsigned now, const WorldPrediction *p) {
    if (now != WM_IDLE) return 1;
    if (p->expected[WM_DMA_BLOCK] < sizeof(WorldMemory) ||
        p->expected[WM_PS_BLOCK] < sizeof(WorldMemory))
        return 1;
    return p->support >= WM_WARMUP && p->next != WM_IDLE && p->votes * 2 > p->support;
}

} // namespace orbe
