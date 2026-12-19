"""Replay the same PCM producer and callback as Muse, without a radio or microphone."""
from pathlib import Path
import tempfile
import subprocess

root = Path(__file__).parent.resolve()
src = (root / "headset.c").read_text()
body = src[src.index("static int32_t pcm("):src.index("static void silence(")]
harness = """
#include "voice.h"
#include "headset.h"
#include <assert.h>
#include <string.h>
static int16_t mono[VOICE_CAPACITY];
static voice_t stream = {.mono=mono};
static atomic_uint format, rejected, received;
static atomic_bool discard;
""" + body + """
int main(void) {
    int16_t input[320], stereo[1920];
    for(int i=0;i<320;i++) input[i]=16000;
    assert(!headset_write(input,320,100));
    atomic_store(&format,(48000u<<2)|2);
    for(int i=0;i<100;i++) {
        assert(headset_write(input,320,50));
        assert(pcm((uint8_t*)stereo, sizeof stereo)==sizeof stereo);
        assert(stereo[2]==2000 && stereo[3]==2000);
    }
    assert(!rejected && received==32000);
    assert(headset_write(input,320,100));
    assert(headset_write(input,320,0));
    pcm((uint8_t*)stereo,sizeof stereo);
    for(int i=0;i<1920;i++) assert(stereo[i]==0);
    for(int i=0;i<6;i++) headset_write(input,320,100);
    assert(rejected==320);
    atomic_store(&format,0);
    assert(!headset_write(input,320,100));
    assert(!pcm(NULL,-1));
    pcm((uint8_t*)stereo,sizeof stereo);
    for(int i=0;i<1920;i++) assert(stereo[i]==0);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/"test"
    subprocess.run(["gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-std=c11",
                    "-I.", "-Imain", "main/voice.c", "-x", "c", "-", "-o", exe],
                   input=harness, text=True, cwd=root, check=True)
    subprocess.run([exe], check=True)
print("Muse audio route OK, 100 blocks, volume, mute, overrun and fallback")
