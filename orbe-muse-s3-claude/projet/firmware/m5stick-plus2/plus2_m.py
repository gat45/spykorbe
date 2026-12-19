"""Incremental Plus2 experiments, applied to a disposable profile L."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
muse = Path(sys.argv[1]) / "components/muse"
stage = int(sys.argv[2])
avatar = muse / "avatar"
pixel = avatar / "muse_pixel.c"


def edit(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"{path.name}: expected a single occurrence of {old[:55]!r}")
    path.write_text(text.replace(old, new))


def section(path, left, right, new):
    text = path.read_text()
    start = text.index(left)
    end = text.index(right, start)
    edit(path, text[start:end], new)


# M1. LVGL samples floor(192*i/128), i.e. positions 3*k and 3*k+1.
# Retain the original 192-space projection and compositing order.
edit(pixel, "grid[192*192]", "grid[128*128]")
edit(pixel, "i<192*192", "i<128*128")
edit(avatar/"scene.h", "    uint16_t *p=&grid[y*192+x],old=*p;", """    if(x%3==2 || y%3==2) return;
    uint16_t *p=&grid[(y-y/3)*128+(x-x/3)],old=*p;""")
edit(pixel, "grid[(3*y)*192+3*x]", "grid[(2*y)*128+2*x]")
edit(pixel, "sample_at[i]=(i*192)/size_px;", "sample_at[i]=(i*128)/size_px;")
edit(pixel, "const uint16_t *src=grid+row*192;", "const uint16_t *src=grid+row*128;")
edit(pixel, "for(int x=x0;x<=x1;x++) dst[x-x0]=src[sample_at[x]];",
     """if(size_px==128) memcpy(dst,src+x0,(x1-x0+1)*sizeof(*dst));
                else for(int x=x0;x<=x1;x++) dst[x-x0]=src[sample_at[x]];""")
edit(pixel, "int row=y*192/size_px;", "int row=y*128/size_px;")
edit(pixel, "int col=x*192/size_px;", "int col=x*128/size_px;")
edit(pixel, "(unsigned)row<192 && (unsigned)col<192 ? grid[row*192+col]",
     "(unsigned)row<128 && (unsigned)col<128 ? grid[row*128+col]")

if stage >= 2:
    import shutil
    shutil.copyfile(here/"orb_worker.h", avatar/"orb_worker.h")
    section(pixel, "typedef struct { float u[4]; TickType_t at; } OrbInput;",
            "#else\nstatic void submit(const float *u) { orb_step", '#include "orb_worker.h"\n')
    edit(muse/"muse_app.c", "\n    muse_ble_apply();",
         "\n    muse_ble_apply();\n    extern void orb_start(void);\n    orb_start();")
