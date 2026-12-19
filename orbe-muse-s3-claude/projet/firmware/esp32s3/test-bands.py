"""Replay SPYKORBE through Muse's real band sender and fake panel, on Linux."""
from pathlib import Path
import tempfile
import subprocess
import sys

sdk = Path(sys.argv[1]).resolve()  # esp32/
tests = sdk / "tests"
muse = sdk / "components/muse"
here = Path(__file__).resolve().parent
src = (tests/"lcd_bands_harness.c").read_text()
# Adapt only the upstream test fixture in memory. Do not edit the SDK.
for old, new in [
    ("#define W 466", "#define W 410"),
    ("#define ROWS 116", "#define ROWS 126"),
    ("cfg.profile.ver_res = 466;", "cfg.profile.ver_res = 502;"),
    ("(size_t)W * 2 * 32", "(size_t)W * 2 * 8"),
    ("int main(int argc, char **argv)", "int upstream_main(int argc, char **argv)"),
    ("static int s_cp_armed", """static unsigned char expected[410*502*2];
static int next_y, chunks;
static int s_cp_armed"""),
    ("s_cp_drawn++;", """if(x1!=0 || x2!=410 || y1!=next_y || y2>502 || y2<=y1 ||
        (y1|y2)&1 || y2-y1>8 || memcmp(data,expected+820*y1,(y2-y1)*820)) abort();
    next_y=y2;
    chunks++;
    s_cp_drawn++;""")
]:
    if src.count(old)!=1:
        raise ValueError(f"Unexpected upstream harness: {old}")
    src = src.replace(old,new)
src += r"""
void draw_orb(unsigned char *,int);
int main(void) {
    s_band_lo=s_band;
    s_band_hi=s_band+sizeof s_band;
    setup();
    for(int frame=0;frame<16;frame++) {
        next_y=0;
        draw_orb(expected,frame);
        for(int y=0;y<502;y+=ROWS) {
            int end=y+ROWS<502?y+ROWS:502;
            memcpy(s_band,expected+820*y,(end-y)*820);
            if(s_draw_cb(&s_fake_disp,NULL,0,y,W,end,s_band,NULL)!=ESP_OK) abort();
            if(!send_step()) abort();
            wire_drain();
            lvgl_wait();
            if(next_y!=end || s_lost_pieces || s_lost_flushes) abort();
        }
    }
    printf("ORB_PANEL_PASS frames=16 chunks=%d bytes=%u\n",chunks,16*820*502);
    return 0;
}
"""
shim = r"""
#include "muse_pixel.h"
void draw_orb(unsigned char *dst,int frame) {
    muse_pose_t pose={.mode=MUSE_MODE_SPEAKING,.t=frame*.12f,.level=frame/16.f};
    muse_pixel_render(&pose);
    muse_pixel_set_size(192);
    uint16_t strip[16*192];
    int lit=0;
    for(int y=0;y<192;y+=16) {
        muse_pixel_scale(strip,192,0,191,y,y+15);
        for(int i=0;i<16*192;i++) {
            int offset=2*((154+y+i/192)*410+108+i%192);
            dst[offset]=strip[i]>>8;
            dst[offset+1]=strip[i]&255;
            lit+=strip[i]!=0;
        }
    }
    if(!lit) __builtin_trap();
}
"""
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    (root/"driver.c").write_text(src)
    (root/"draw.c").write_text(shim)
    subprocess.run(["cc","-O2","-std=c11","-I",tests/"lcd_bands_fakes","-I",tests,
                    "-I",muse,root/"driver.c",root/"draw.c",here/"avatar/muse_pixel.c",
                    "-pthread","-lm","-o",root/"test"],check=True)
    subprocess.run([root/"test"],timeout=30,check=True)
