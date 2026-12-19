#pragma once
typedef struct { int battery_pct; } muse_power_t;
static inline muse_power_t muse_state_power(void) { return (muse_power_t){80}; }
static inline void muse_state_nudge(void) {}
