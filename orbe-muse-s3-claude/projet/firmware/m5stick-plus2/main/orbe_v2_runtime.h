#ifndef ORBE_V2_RUNTIME_H
#define ORBE_V2_RUNTIME_H
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct ov_context ov_context;
/* Caller supplies aligned storage (malloc or a suitably aligned static buffer).
 * One owner per context. Reset before first use and after reaching max context.
 * Caller output arrays: vocab floats, layers ints (route optional).
 * rates: NULL (language only) or four finite floats. Sensor API experimental.
 */
size_t ov_size(void);
size_t ov_align(void);
void ov_reset(ov_context *c);
int ov_step(ov_context *c,int id,const float *rates,float *logits,int *route);
int ov_step_sensor(ov_context *c,int id,const float *sensors,float *logits,int *route);
#ifdef __cplusplus
}
#endif
#endif
