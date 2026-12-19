// Enveloppe C autour du predicteur d'origine (esp32s3/avatar/forecast.h).
#define ORB_FORECAST_V1 1   /* bit-exact twin of the v1 predictor */
#include "../../esp32s3/avatar/forecast.h"

#include <string.h>

static OrbForecast g_f;

void orig_forecast_reset(void) { memset(&g_f, 0, sizeof g_f); }
void orig_forecast_step(const float pose[4], const float rates[11], const float now[3]) {
    forecast_step(&g_f, pose, rates, now);
}
unsigned orig_forecast_sizeof(void) { return (unsigned)sizeof g_f; }
void orig_forecast_copy(void *dst) { memcpy(dst, &g_f, sizeof g_f); }
