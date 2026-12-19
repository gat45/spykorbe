#pragma once
#include <stdbool.h>
#include <stdint.h>

// Only a previously connected, explicitly selected peer is eligible.
typedef struct {
    bool enabled;
    unsigned attempts;
    int64_t at;
} retry_t;

static inline bool retry_schedule(retry_t *r, int64_t now)
{
    if (!r->enabled || r->attempts >= 3) {
        *r = (retry_t){0};
        return false;
    }
    r->at = now + (2000000LL << r->attempts++);
    return true;
}
