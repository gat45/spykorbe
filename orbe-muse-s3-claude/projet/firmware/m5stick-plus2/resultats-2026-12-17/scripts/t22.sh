set -e
W=/dev/shm/aio.xgGQq6; M=$W/aio/esp32/components/muse
grep -c "CONFIG_ESP_WIFI_TASK_PINNED_TO_CORE_0=y" $W/build/sdkconfig
python3 - "$M" <<'PY'
import sys,subprocess,tempfile,pathlib
m=pathlib.Path(sys.argv[1]); src=(m/'headset.c').read_text()
body=src[src.index("static int32_t pcm("):src.index("static void silence(")]
h='''#include "voice.h"
#include <assert.h>
#include <string.h>
#include <stdbool.h>
#include <stdio.h>
bool plus2_hfp_write(const int16_t*a,size_t b,int c){(void)a;(void)b;(void)c;return false;}
int plus2_route_get(void){return 2;}
#define ROUTE_LOCAL 0
static int16_t mono[VOICE_CAPACITY]; static voice_t stream={.mono=mono};
static atomic_uint format,rejected,received,a_in,a_nz,a_peak,underruns; static atomic_bool discard;
static bool primed; enum{PRIME=4000};
'''+body+'''
int main(void){
 int16_t in[320]; int16_t st[2*441*2]; for(int i=0;i<320;i++) in[i]=8000;
 atomic_store(&format,(44100u<<2)|2);
 for(int i=0;i<12;i++) headset_write(in,320,100);          /* 240 ms: below head start */
 pcm((uint8_t*)st,sizeof st); assert(st[0]==0 && !primed);
 headset_write(in,320,100); headset_write(in,320,100);      /* 280 ms */
 pcm((uint8_t*)st,sizeof st); assert(primed && st[2]==4000); /* 100 for 100%%, /2 */
 for(int i=0;i<40;i++) pcm((uint8_t*)st,sizeof st);         /* drain past empty */
 assert(!primed && underruns==1);
 for(int i=0;i<24;i++) headset_write(in,320,100);           /* 500 ms fits */
 assert(rejected==0); headset_write(in,320,100); assert(rejected>0);
 printf("pcm head start ok, under=%u\\n",underruns);
}
'''
with tempfile.TemporaryDirectory() as t:
    exe=pathlib.Path(t)/'x'
    subprocess.run(['gcc','-O2','-Wall','-Wextra','-std=c11','-I'+str(m),str(m/'voice.c'),'-x','c','-','-o',exe],input=h,text=True,check=True)
    subprocess.run([exe],check=True)
PY
