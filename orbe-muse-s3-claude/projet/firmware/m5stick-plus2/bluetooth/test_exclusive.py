"""Exercise generated M4.5 callbacks with fake time and no radio."""
from pathlib import Path
import subprocess
import sys
import tempfile

m = Path(sys.argv[1]) / "components/muse"
h = (m / "plus2_hfp.c").read_text()
b = (m / "boards/board_m5stack_stickc_plus2.c").read_text()
assert "gpio_set_level(BUZZER, 0)" in b
assert not any(k in b for k in ("i2s_new_channel", "i2s_channel_", "s_mic_rx", "s_spk_tx"))
code = """
#include <stdint.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <string.h>
#include <assert.h>
typedef unsigned TickType_t;
typedef int audio_codec_data_if_t;
#define configTICK_RATE_HZ 1000
#define MUSE_AUDIO_RATE 16000
#define ESP_CODEC_DEV_OK 0
#define ROUTE_HFP 1
#define ESP_HF_VR_STATE_ENABLED 1
#define ESP_LOGI(...)
static unsigned ms=100, delay, hangups, assistants;
static uint8_t peer[6]={1};
static bool enabled=true, slc=true, requested;
static unsigned plus2_route_get(void){return ROUTE_HFP;}
static bool plus2_hfp_busy(void){return requested;}
static unsigned esp_timer_get_time(void){return ms*1000;}
static void vTaskDelay(unsigned ticks){delay+=ticks;}
static void muse_state_nudge(void){}
enum {ESP_HF_CHUP_RESPONSE_EVT,ESP_HF_BVRA_RESPONSE_EVT};
typedef struct {
    struct {uint8_t remote_addr[6]; int value;} vra_rep, chup_rep;
} event_data;
""" + b[b.index("static void pace_stereo"):b.index("static esp_err_t audio_init(")] + h[
    h.index("static atomic_uint start_ms"):h.index("static void event(")
] + """
static void handle(int event,event_data *p){
    switch(event){
""" + h[h.index("    case ESP_HF_CHUP_RESPONSE_EVT:"):h.index("    case ESP_HF_DIAL_EVT:")] + """
    }
}
int main(void){
    uint8_t data[1280];
    memset(data,0xff,sizeof data);
    assert(mic_read(NULL,data,sizeof data)==0 && delay==20);
    for(unsigned i=0;i<sizeof data;i++) assert(!data[i]);
    assert(spk_write(NULL,data,sizeof data)==0 && delay==40);
    event_data e={0};
    e.vra_rep.value=1;
    handle(ESP_HF_BVRA_RESPONSE_EVT,&e);
    assert(!plus2_take_key(false));
    e.vra_rep.remote_addr[0]=1;
    handle(ESP_HF_BVRA_RESPONSE_EVT,&e);
    ms+=1500;
    assert(!plus2_take_key(false));
    handle(ESP_HF_BVRA_RESPONSE_EVT,&e);
    assert(plus2_take_key(false) && !plus2_take_key(false));
    requested=true;
    assert(spk_write(NULL,data,sizeof data)==0 && delay==40);
    handle(ESP_HF_CHUP_RESPONSE_EVT,&e);
    assert(!plus2_take_key(true));
    e.chup_rep.remote_addr[0]=1;
    handle(ESP_HF_CHUP_RESPONSE_EVT,&e);
    assert(plus2_take_key(true) && !plus2_take_key(true));
    handle(ESP_HF_BVRA_RESPONSE_EVT,&e);
    assert(plus2_take_key(true));
    requested=false;
    slc=false;
    handle(ESP_HF_BVRA_RESPONSE_EVT,&e);
    assert(!plus2_take_key(false));
}
"""
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / "exclusive"
    subprocess.run(["cc", "-std=c11", "-Wall", "-Werror", "-x", "c", "-", "-o", exe],
                   text=True, input=code, check=True)
    subprocess.run([exe], check=True)
print("Local silence, pacing, selected peer, key expiry, start and stop OK")
