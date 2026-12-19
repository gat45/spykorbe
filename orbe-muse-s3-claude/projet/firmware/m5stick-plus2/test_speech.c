// Compile against Muse's own muse_spk_dsp.c with -lm on the host.
#include "muse_spk_dsp.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static void measure(int hz, int amplitude) {
    muse_spk_chain_t chain = {0};
    double g = 0, h = 0;
    int peak = 0;
    for (int k = 0; k < 50; k++) {
        int16_t block[320];
        for (int i = 0; i < 320; i++) {
            block[i] = lround(amplitude * sin(6.28318530718 * hz * (k*320+i) / 16000));
            unsigned d = abs(block[i]) * 6;
            unsigned y = d <= 12000 ? d : 12000 + 20767u*(d-12000)/(20767+d-12000);
            if (k >= 25) g += (double)y*y;
        }
        muse_spk_chain_run(&chain, block, 320, 16000);
        for (int i = 0; i < 320; i++) {
            if (abs(block[i]) > peak) peak = abs(block[i]);
            if (k >= 25) h += (double)block[i]*block[i];
        }
    }
    printf("%d Hz amplitude %d G %.2f H %.2f dBFS peak H %d\n", hz, amplitude,
           10*log10(g/8000/1073741824), 10*log10(h/8000/1073741824), peak);
    if (peak >= 32767 || (hz == 2000 && h == 0) || (hz == 150 && h >= g)) exit(1);
}
int main(void) {
    measure(150, 2000);
    measure(2000, 500);
    measure(2000, 12000);
    measure(3500, 3000);
}
