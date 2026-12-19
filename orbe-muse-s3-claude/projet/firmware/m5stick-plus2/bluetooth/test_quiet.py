"""Compare generated Plus2 drivers on host. Arguments are esp32 directories."""
import subprocess
import sys
import tempfile
from pathlib import Path

def test(root, quiet, route=0):
    m = Path(root) / "components/muse"
    board = (m / "boards/board_m5stack_stickc_plus2.c").read_text()
    driver = board[board.index("static int spk_write("):board.index("static esp_err_t audio_init(")]
    program = """
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define SPK_UP 3
#define SPK_BLOCK 64
#define MUSE_AUDIO_RATE 16000
#define ESP_LOGE(...)
#define ESP_LOGI(...)
#define ESP_OK 0
#define ESP_CODEC_DEV_OK 0
#define ESP_CODEC_DEV_WRITE_FAIL -1
#define portMAX_DELAY 0
#define s_spk_tx 0
typedef void audio_codec_data_if_t;
enum { ROUTE_LOCAL, ROUTE_HFP, ROUTE_MUSIC };
static int route;
unsigned plus2_route_get(void){return route;}
static int busy, s_dsm=32768, s_spk_prev;
static unsigned bits_on, bytes;
int plus2_hfp_busy(void){return busy;}
int i2s_channel_write(int chan,uint16_t *p,size_t n,size_t *written,int wait){
    for(size_t i=0;i<n/2;i++) bits_on+=__builtin_popcount(p[i]);
    bytes+=n;
    *written=n;
    return 0;
}
""" + driver + """
int main(void){
    int16_t pcm[642]={0};
    for(int pass=0;pass<4;pass++){
        busy=pass==1 || pass==2;
        if(ROUTE_TEST && pass==2) {
            busy=0; // between calls while the Bluetooth link is down
            route=ROUTE_TEST;
        } else route=ROUTE_LOCAL;
        if(pass==2) for(int i=0;i<642;i++) pcm[i]=i%4<2?-32768:32767;
        bytes=bits_on=0;
        assert(!spk_write(NULL,(uint8_t*)pcm,sizeof pcm));
        assert(bytes==321*12);
        printf("%u ",bits_on);
        if(pass<2) assert(bits_on==(busy && QUIET ? 0 : 321*48));
        if(pass==2 && QUIET) assert(bits_on==0);
        if(pass==3) assert(bits_on>0);
    }
    puts("OK");
}
"""
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work)/"test"
        subprocess.run(["gcc","-O2",f"-DROUTE_TEST={route}",f"-DQUIET={quiet}","-fsanitize=undefined",
                        "-fno-sanitize-recover=all","-x","c","-","-o",exe],
                       input=program,text=True,check=True)
        subprocess.run([exe],check=True)

if __name__=="__main__":
    test(sys.argv[1],0)
    test(sys.argv[2],1)
    if len(sys.argv)>3:
        for route in (1,2):
            test(sys.argv[3],1,route)
