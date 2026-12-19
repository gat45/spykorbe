// Portage du test orb_budget (test_budget.c) sur le moteur C++.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>

#include "../engine/orbe_engine.hpp"

int main() {
    const float u[4] = {.1f, .2f, .3f, .4f};
    unsigned normal = 0, limited = 0;
    for (unsigned n = 0; n < 2; ++n) {
        for (unsigned trial = 0; trial < 128; ++trial) {
            orbe::Engine e;
            e.orb.large = n;
            e.orb.phase = trial;
            e.orb.pulse = 4;
            e.budget = orbe::Budget{};
            e.orb.net[n].w[0][0] = .375f;
            e.orb.net[1 - n].w[0][0] = .875f;
            e.orb.cells[275].precision = 3;
            uint32_t t = UINT32_MAX - 900;
            for (unsigned k = 0; k < 256; k++, t += 100) {
                unsigned char frozen[sizeof(orbe::Cell) * 200];
                std::memcpy(frozen, &e.orb.cells[100], sizeof frozen);
                e.budget_step(u, t, true);
                assert(e.budget.limited && !e.orb.large && !e.orb.pulse && e.orb.phase == 1);
                assert(!std::memcmp(frozen, &e.orb.cells[100], sizeof frozen));
                if (!k) assert(e.orb.net[0].w[0][0] == .375f);
                if (!trial && !n && k < 128) {
                    normal += 100 + (k >= 88 ? 200 : 0);
                    limited += 100;
                }
            }
            assert(e.orb.net[0].length == 16);
            for (unsigned k = 1; k < 10; ++k, t += 100) {
                e.budget_step(u, t, false);
                assert(e.budget.limited && !e.orb.large);
            }
            orbe::Engine copy = e;
            copy.select(n);
            copy.step(u);
            e.budget_step(u, t, false);
            assert(!e.budget.limited && e.orb.large == n && !e.orb.pulse && e.orb.phase == 1);
            assert(!std::memcmp(copy.orb.net[n].w, e.orb.net[n].w, sizeof(e.orb.net[n].w)));
        }
    }
    orbe::WorldPrediction p{};
    p.next = orbe::WM_SPEAK;
    p.support = orbe::WM_WARMUP;
    p.votes = orbe::WM_WARMUP / 2;
    assert(!orbe::Engine::anticipates_audio(&p));
    p.votes++;
    assert(orbe::Engine::anticipates_audio(&p));
    p.next = orbe::WM_IDLE;
    assert(!orbe::Engine::anticipates_audio(&p));
    assert(normal == 20800 && limited == 12800);
    std::printf("Budget OK, 256 transitions, updates %u -> %u per 128 steps\n", normal * 5, limited * 5);
    return 0;
}
