#include <stdio.h>
#include "jepa_hw_infer.h"
#include "check_jepa_data.h"
int main(void){static HwJepa j; float z[HWJ_D]; int ready=0;
 for(int t=0;t<N;t++) ready=hwj_step(&j,seq[t],z);
 float e=0; for(int i=0;i<HWJ_D;i++){float d=fabsf(z[i]-want[i]); if(d>e)e=d;}
 printf("max_abs_err=%g ready=%d surprise=%g\n",e,ready,j.surprise);
 return !(e<1e-4f && ready);}
