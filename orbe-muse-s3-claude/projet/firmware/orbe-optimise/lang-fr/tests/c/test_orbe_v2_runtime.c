/* Compile with generated orbe_v2_weights.h and runtime, ASAN+UBSAN on host. */
#include "orbe_v2_runtime.h"
#include "orbe_v2_weights.h"
#include <assert.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
int main(void){
    ov_context *c=malloc(ov_size());assert(c);
    assert((size_t)c%ov_align()==0);
    float z[OV],ref[OV],s[4]={.1f,.2f,.3f,.4f};int route[OL];
    ov_reset(c);assert(ov_step(c,-1,NULL,z,route)==-1);
    float bad[4]={NAN,0,0,0};assert(ov_step_sensor(c,0,bad,z,route)==-2);
    assert(ov_step_sensor(c,1,s,ref,route)==0);
    for(unsigned i=1;i<OT;i++)assert(ov_step_sensor(c,(int)(i%OV),s,z,route)==0);
    assert(ov_step(c,0,NULL,z,route)==-1);
    ov_reset(c);assert(ov_step_sensor(c,1,s,z,route)==0);
    assert(memcmp(z,ref,sizeof(z))==0);
    free(c);printf("PASS runtime reset, sensor NaN, bounds, overflow, replay; context=%zu\n",ov_size());return 0;
}
