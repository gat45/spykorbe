#include <assert.h>
#include <stdio.h>
#include "hf_pcm.h"
int main(void)
{
    int16_t samples[HF_SAMPLES],in[320],out[320];
    HfQueue q={.pcm=samples};
    for(int k=0;k<2000;k++) {
        unsigned ratio=(k%2)+1;
        for(int i=0;i<320;i++) in[i]=(int16_t)(k+i*457);
        hf_push(&q,in,320/ratio,ratio,100);
        assert(hf_pop(&q,out,320,1)==320);
        for(unsigned j=0;j<320;j++) assert(out[j]==in[j/ratio]);
        hf_push(&q,in,320,1,100);
        assert(hf_pop(&q,out,320/ratio,ratio)==320/ratio);
        for(unsigned j=0;j<320/ratio;j++)
            assert(out[j]==(in[j*ratio]+in[j*ratio+ratio-1])/2);
    }
    assert(q.lost==0 && q.shortfall==0);
    for(int k=0;k<6;k++) hf_push(&q,in,320,1,25);
    assert(q.lost==320 && !hf_space(&q));
    for(int k=0;k<5;k++) assert(hf_pop(&q,out,320,1)==320);
    assert(!hf_pop(&q,out,320,1));
    for(unsigned j=0;j<320;j++) assert(out[j]==0);
    puts("HFP PCM OK, 2000 blocks at 8/16 kHz, overrun and silence");
}
