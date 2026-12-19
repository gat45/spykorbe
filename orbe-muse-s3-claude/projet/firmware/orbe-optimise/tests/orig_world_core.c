// Enveloppe C autour du modele de monde d'origine (orb_world.h).
#include "../../m5stick-plus2/orb_world.h"

#include <string.h>

static OrbWorld g_world;

void orig_world_reset(void) { memset(&g_world, 0, sizeof g_world); }
void orig_world_step(const WorldSample *s, WorldPrediction *out) { *out = world_step(&g_world, s); }
unsigned orig_world_sizeof(void) { return (unsigned)sizeof(OrbWorld); }
void orig_world_snapshot(void *dst) { memcpy(dst, &g_world, sizeof g_world); }
int orig_world_valid(const WorldMemory *m) { return world_valid(m); }
unsigned orig_world_checksum(const WorldMemory *m) { return (unsigned)world_checksum(m); }
int orig_world_defer(unsigned now, const WorldPrediction *p) { return world_defer(now, p); }
unsigned orig_world_memory_size(void) { return (unsigned)sizeof(WorldMemory); }
