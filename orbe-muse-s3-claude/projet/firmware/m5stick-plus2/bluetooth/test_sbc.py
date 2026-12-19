"""Exercise the actual IDF counter and queue limit before and after the patch."""
from pathlib import Path
import subprocess
import sys
import re
import tempfile

old = (Path(sys.argv[1]) / "components/bt/host/bluedroid/btc/profile/std/a2dp/btc_a2dp_source.c").read_text()
new = Path(sys.argv[2]).read_text()
signature = "static UINT8 btc_get_num_aa_frame(void)\n{\n    "
assert old != new
expected = old.replace(signature + "UINT8 result", signature + "UINT32 result")
# plus2 M6 s23 may also shrink the per-packet buffer to an MTU-sized one.
s23 = re.sub(r"(#define BTC_MEDIA_AA_BUF_SIZE +)\(4096\+16\)", r"\1(1280+16)", expected)
assert new in (expected, s23)


def counter(src, name):
    routine = src.split(signature, 1)[1]
    result = routine.split("\n", 1)[0]
    body = routine[routine.index("/* calculate nbr of frames pending"):routine.index('BTC_TRACE_VERBOSE("WRITE')]
    body = body.replace("a2dp_source_local_param.btc_aa_src_cb.media_feeding_state.pcm.counter", "debt")
    return f"static unsigned {name}(UINT32 debt, UINT32 queued) {{\n{result}\n{body}\nreturn result;\n}}\n"


limits = "\n".join(re.findall(r"^#define MAX_(?:PCM_FRAME_NUM_PER_TICK|OUTPUT_A2DP_SRC_FRAME_QUEUE_SZ).*", new, re.M))
test = """
#include <stdint.h>
#include <assert.h>
typedef uint8_t UINT8;
typedef uint32_t UINT32;
#define pcm_bytes_per_frame 512u
#define fixed_queue_length(q) queued
#define APPL_TRACE_EVENT(...)
""" + limits + "\n" + counter(old, "old") + counter(new, "patched") + """
int main(void) {
    assert(old(256*512u,0)==0);
    assert(old(257*512u,0)==1);
    for(unsigned n=0;n<=1024;n++)
        for(unsigned q=0;q<=MAX_OUTPUT_A2DP_SRC_FRAME_QUEUE_SZ;q++) {
            unsigned cap=MAX_OUTPUT_A2DP_SRC_FRAME_QUEUE_SZ-q;
            if(cap>MAX_PCM_FRAME_NUM_PER_TICK) cap=MAX_PCM_FRAME_NUM_PER_TICK;
            assert(patched(n*512u+17,q)==(n<cap?n:cap));
        }
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = str(Path(tmp) / "sbc")
    subprocess.run(["gcc", "-std=c11", "-Wall", "-Werror", "-x", "c", "-", "-o", exe],
                   input=test, text=True, check=True)
    subprocess.run([exe], check=True)
print("SBC counter OK, 0..1024 pending frames, all valid queue lengths")
