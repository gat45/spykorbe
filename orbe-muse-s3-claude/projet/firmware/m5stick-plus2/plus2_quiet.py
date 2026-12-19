"""M4.2 only. Preserve I2S pacing but send idle bits on a headset call."""
from pathlib import Path
import sys

m = Path(sys.argv[1]) / "components/muse"
board = m / "boards/board_m5stack_stickc_plus2.c"
hfp = m / "plus2_hfp.c"

def edit(p, old, new):
    s = p.read_text()
    if s.count(old) != 1:
        raise SystemExit(f"Unexpected {p.name}: {old[:48]}")
    p.write_text(s.replace(old, new))

edit(board, "static int32_t s_dsm;", """#include "../plus2_hfp.h"
static int32_t s_dsm;""")
edit(board, """        uint16_t *out = bits;
        for (int i = 0; i < n; i++) {""", """        uint16_t *out = bits;
        // Zero PCM produces a 50% bit density. Match auto_clear instead.
        if (plus2_hfp_busy()) {
            size_t words = (size_t)n * SPK_UP * 2;
            memset(bits, 0, words * sizeof(bits[0]));
            out += words;
            s_dsm = 0x8000;
            s_spk_prev = 0;
        } else for (int i = 0; i < n; i++) {""")
edit(hfp, "static atomic_uint rate,", """static atomic_uint tx_nonzero, tx_loud, tx_peak;
static atomic_uint rate,""")
edit(hfp, "void plus2_hfp_stats(void)\n{", """void plus2_hfp_stats(void)
{
    ESP_LOGI(TAG,"out_nonzero=%u out_above256=%u out_peak=%u",
        (unsigned)tx_nonzero,(unsigned)tx_loud,(unsigned)tx_peak);""")
edit(hfp, "        atomic_fetch_add(&played,n);", """        // Count actual samples after gain and decimation, never store voice.
        unsigned peak=0, nonzero=0, loud=0;
        for(unsigned i=0;i<n;i++) {
            int16_t v;
            memcpy(&v,buf+2*i,sizeof v);
            unsigned mag=v<0 ? -(int)v : v;
            if(mag>peak) peak=mag;
            nonzero+=mag!=0;
            loud+=mag>256;
        }
        if(peak>tx_peak) tx_peak=peak;
        atomic_fetch_add(&tx_nonzero,nonzero);
        atomic_fetch_add(&tx_loud,loud);
        atomic_fetch_add(&played,n);""")
