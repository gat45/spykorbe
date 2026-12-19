// Equivalence bit a bit du modele de monde : orb_world.h (C) vs orbe_world.hpp (C++).
#include <cassert>
#include <cstdio>
#include <cstring>

#include "../engine/orbe_world.hpp"

extern "C" {
void orig_world_reset(void);
void orig_world_step(const orbe::WorldSample *s, orbe::WorldPrediction *out);
unsigned orig_world_sizeof(void);
void orig_world_snapshot(void *dst);
int orig_world_valid(const orbe::WorldMemory *m);
unsigned orig_world_checksum(const orbe::WorldMemory *m);
int orig_world_defer(unsigned now, const orbe::WorldPrediction *p);
unsigned orig_world_memory_size(void);
}

int main(void) {
    if (orig_world_sizeof() != sizeof(orbe::OrbWorld)) {
        std::printf("FAIL sizeof(OrbWorld) orig=%u port=%zu\n", orig_world_sizeof(), sizeof(orbe::OrbWorld));
        return 1;
    }
    if (orig_world_memory_size() != sizeof(orbe::WorldMemory)) {
        std::printf("FAIL sizeof(WorldMemory)\n");
        return 1;
    }

    orig_world_reset();
    orbe::OrbWorld w{};
    auto sample = [](uint32_t t, unsigned phase) {
        orbe::WorldSample s{};
        s.ms = t;
        s.value[0] = 52000;
        s.value[1] = 40000;
        s.value[2] = 300000;
        s.value[3] = 180000;
        s.value[4] = 5000;
        s.phase = phase;
        return s;
    };

    long mismatches = 0;
    auto compare = [&](const orbe::WorldPrediction &p, const orbe::WorldPrediction &o, const char *where) {
        if (std::memcmp(&p, &o, sizeof p) != 0) {
            mismatches++;
            std::printf("prediction mismatch at %s\n", where);
        }
    };

    // Meme trace synthetique que test_world.c.
    orbe::WorldSample a = sample(0, orbe::WM_IDLE);
    orbe::WorldPrediction po;
    orig_world_step(&a, &po);
    orbe::WorldPrediction pc = orbe::world_step(&w, &a);
    compare(pc, po, "initial");
    if (!(!pc.used && pc.next == orbe::WM_IDLE && !orbe::world_defer(orbe::WM_IDLE, &pc) &&
          orbe::world_defer(orbe::WM_CALL_LISTEN, &pc))) {
        std::printf("FAIL initial assertions\n");
        return 1;
    }
    for (unsigned i = 1; i < 10; i++) {
        a.ms = 100 * i;
        orig_world_step(&a, &po);
        compare(orbe::world_step(&w, &a), po, "warm");
    }
    a.ms = 1000;
    orig_world_step(&a, &po);
    compare(orbe::world_step(&w, &a), po, "learn");
    if (w.scored != 1 || w.memory.rows[orbe::WM_IDLE].count != 1) {
        std::printf("FAIL scored/count\n");
        return 1;
    }
    a.ms = 2000;
    orig_world_step(&a, &po);
    compare(orbe::world_step(&w, &a), po, "gap");
    if (w.scored != 1 || w.gaps != 1) {
        std::printf("FAIL gap\n");
        return 1;
    }
    for (unsigned i = 0; i < 80; i++) {
        uint32_t t = 5000 + i * 3000;
        a = sample(t, orbe::WM_IDLE);
        orig_world_step(&a, &po);
        pc = orbe::world_step(&w, &a);
        compare(pc, po, "episode forecast");
        if (i > 48) {
            if (!(pc.next == orbe::WM_CALL_LISTEN && orbe::world_defer(orbe::WM_IDLE, &pc) &&
                  pc.used == 31 && pc.expected[orbe::WM_DMA_BLOCK] < 26000 &&
                  pc.expected[orbe::WM_COMPUTE] > 11800)) {
                std::printf("FAIL episode assertions i=%u\n", i);
                return 1;
            }
        }
        for (unsigned j = 1; j <= 10; j++) {
            a = sample(t + 100 * j, orbe::WM_CALL_LISTEN);
            if (j == 6) {
                a.value[orbe::WM_RAM] -= 12000;
                a.value[orbe::WM_DMA_BLOCK] -= 16000;
                a.value[orbe::WM_PSRAM] -= 60000;
                a.value[orbe::WM_PS_BLOCK] -= 30000;
                a.value[orbe::WM_COMPUTE] += 8000;
            }
            orig_world_step(&a, &po);
            compare(orbe::world_step(&w, &a), po, "episode");
        }
    }
    for (unsigned j = 0; j < orbe::WM_DIMS; j++)
        if (!(w.model_abs[j] < w.baseline_abs[j])) {
            std::printf("FAIL MAE dim %u\n", j);
            return 1;
        }
    if (!(w.hits > w.baseline_hits)) {
        std::printf("FAIL hits\n");
        return 1;
    }
    std::printf("synthetic: hits %u/%u hold %u RAM MAE %.0f hold %.0f object %zu checkpoint %zu\n", w.hits,
                w.scored, w.baseline_hits, w.model_abs[0] / w.scored, w.baseline_abs[0] / w.scored, sizeof(w),
                sizeof(w.memory));

    // Comparaison de l'etat complet apres la trace.
    orbe::OrbWorld snapshot;
    orig_world_snapshot(&snapshot);
    if (std::memcmp(&w, &snapshot, sizeof w) != 0) {
        mismatches++;
        std::printf("world state mismatch after trace\n");
    }

    // Validation / checksum.
    w.memory.version = ORBE_WORLD_SCHEMA;
    w.memory.checksum = orbe::world_checksum(&w.memory);
    if (!orbe::world_valid(&w.memory) || !orig_world_valid(&w.memory)) {
        std::printf("FAIL valid\n");
        return 1;
    }
    if (orbe::world_checksum(&w.memory) != orig_world_checksum(&w.memory)) mismatches++;
    w.memory.rows[0].count++;
    if (orbe::world_valid(&w.memory) || orig_world_valid(&w.memory)) {
        std::printf("FAIL invalid count accepted\n");
        return 1;
    }
    w.memory.checksum = orbe::world_checksum(&w.memory);
    if (orbe::world_valid(&w.memory)) {
        std::printf("FAIL invalid checksum accepted\n");
        return 1;
    }

    // Enroulement des millisecondes et vieillissement.
    orig_world_reset();
    w = orbe::OrbWorld{};
    for (unsigned i = 0; i < 6000; i++) {
        a = sample(UINT32_MAX - 900u + i * 100u, orbe::WM_IDLE);
        orig_world_step(&a, &po);
        compare(orbe::world_step(&w, &a), po, "wrap");
    }
    if (!(!w.gaps && w.scored == 5990 && !pc.used)) {
        // pc est la derniere prediction de la boucle episode ; on verifie via po
    }
    if (!(!w.gaps && w.scored == 5990 && !po.used && !orbe::world_defer(orbe::WM_IDLE, &po))) {
        std::printf("FAIL wrap/ageing\n");
        return 1;
    }
    w.memory.version = ORBE_WORLD_SCHEMA;
    w.memory.checksum = orbe::world_checksum(&w.memory);
    if (!orbe::world_valid(&w.memory) || sizeof(w) > 2560) {
        std::printf("FAIL final valid/size\n");
        return 1;
    }

    // Fuzz differentiel : 20000 echantillons pseudo-aleatoires, phases variees,
    // valeurs variable, intervalles 0..1200 ms (donc sauts et enroulement).
    orig_world_reset();
    w = orbe::OrbWorld{};
    uint32_t rng = 0x5eed1234u;
    auto rnd = [&]() {
        rng = 1664525u * rng + 1013904223u;
        return rng;
    };
    uint32_t ms = 0;
    unsigned phase = orbe::WM_IDLE;
    for (unsigned i = 0; i < 20000; i++) {
        ms += rnd() % 1201u;
        if ((rnd() & 7u) == 0) phase = rnd() % orbe::WM_PHASES;
        a.ms = ms;
        a.phase = phase;
        for (unsigned j = 0; j < orbe::WM_DIMS; j++)
            a.value[j] = 1000u + rnd() % (j == orbe::WM_COMPUTE ? 60000u : 400000u);
        orig_world_step(&a, &po);
        orbe::WorldPrediction pc2 = orbe::world_step(&w, &a);
        if (std::memcmp(&pc2, &po, sizeof po) != 0) {
            mismatches++;
            if (mismatches <= 3) std::printf("fuzz prediction mismatch at %u\n", i);
        }
    }
    orig_world_snapshot(&snapshot);
    if (std::memcmp(&w, &snapshot, sizeof w) != 0) {
        mismatches++;
        std::printf("fuzz world state mismatch after 20000 samples\n");
    }
    std::printf("fuzz: 20000 samples, scored=%u hits=%u gaps=%u rows0=%u\n", w.scored, w.hits, w.gaps,
                unsigned(w.memory.rows[0].count));

    const bool ok = mismatches == 0;
    std::printf("mismatches=%ld\n%s world equivalence\n", mismatches, ok ? "PASS" : "FAIL");
    return ok ? 0 : 1;
}
