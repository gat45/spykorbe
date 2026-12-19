#pragma once
#include <stdbool.h>
#include "cortex.h"
#include "orb_world.h"

// Only the Orbe worker owns this state. No allocation, no extra cortex.
typedef struct {
    bool limited, resume_large;
    uint32_t last_busy;
} OrbBudget;

static inline bool orb_anticipates_audio(const WorldPrediction *p)
{
    if (p->support < WM_WARMUP || p->votes * 2 <= p->support) return false;
    switch (p->next) {
    case WM_LISTEN: case WM_THINK: case WM_SPEAK: case WM_TRANSFER:
    case WM_CALL_LISTEN: case WM_CALL_THINK: case WM_CALL_SPEAK: case WM_CALL_OTHER:
        return true;
    default: return false;
    }
}

static inline void orb_select(Orb *o, unsigned large)
{
    if (o->large != large) {
        o->net[large] = o->net[o->large];
        memcpy(o->cells + 100*large, o->cells + 100*o->large, 100*sizeof(OrbCell));
        if (large) {
            // No old spikes after a long pause. Keep the learned precision bank.
            for (unsigned i=200; i<300; ++i)
                o->cells[i] = (OrbCell){.precision=o->cells[i].precision};
        }
        o->large = large;
    }
    o->phase = o->pulse = 0;
    o->net[large].loss = 0;
}

static inline void orb_budget_step(OrbBudget *b, Orb *o, const float *u,
                                   uint32_t now_ms, bool busy)
{
    if (busy) {
        b->last_busy = now_ms;
        if (!b->limited) {
            b->limited = true;
            b->resume_large = o->large;
            orb_select(o, 0);
        }
    }
    if (b->limited && now_ms - b->last_busy >= WM_HORIZON_MS) {
        orb_select(o, b->resume_large);
        b->limited = false;
    }
    // Discard a partial comparison. Keep learning in the active network.
    // The usual warm-up and scoring resume only after the cooldown.
    if (b->limited) o->phase = 0;
    orb_step(o, u);
}
