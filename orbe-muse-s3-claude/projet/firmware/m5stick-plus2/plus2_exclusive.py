"""M4.5: headset-only audio and explicit hands-free call controls."""
from pathlib import Path
import sys

m = Path(sys.argv[1]) / "components/muse"


def swap(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new)


import os
# PLUS2_LOCAL_AUDIO=1 keeps the stock PDM microphone and buzzer (I2S0/I2S1, ~4 KB
# of internal DMA RAM) and only applies the headset call controls below.
local_audio = os.environ.get("PLUS2_LOCAL_AUDIO") == "1"
b = m / "boards/board_m5stack_stickc_plus2.c"
s = b.read_text()
s = s[:s.index("static i2s_chan_handle_t s_mic_rx")] + """
#include "../plus2_hfp.h"
#include <string.h>
""" + s[s.index("static esp_err_t init(void)"):]
s = swap(s, "    rtc_gpio_hold_en(POWER_HOLD);", """    rtc_gpio_hold_en(POWER_HOLD);
    ESP_RETURN_ON_ERROR(gpio_set_level(BUZZER, 0), TAG, "buzzer low");
    const gpio_config_t quiet = {.pin_bit_mask = BIT64(BUZZER), .mode = GPIO_MODE_OUTPUT};
    ESP_RETURN_ON_ERROR(gpio_config(&quiet), TAG, "buzzer off");""")
s = s[:s.index("static int mic_enable(")] + """
// SDK codec handles remain valid, with neither I2S controller allocated.
static int silent_enable(const audio_codec_data_if_t *h, esp_codec_dev_type_t type, bool on)
{
    (void)h; (void)type; (void)on;
    return ESP_CODEC_DEV_OK;
}

static void set_mic_gain(esp_codec_dev_handle_t mic, int db)
{
    (void)mic; (void)db;
}

static void pace_stereo(int size)
{
    TickType_t ticks = (uint64_t)size * configTICK_RATE_HZ / (4 * MUSE_AUDIO_RATE);
    vTaskDelay(ticks ? ticks : 1);
}

static int mic_read(const audio_codec_data_if_t *h, uint8_t *data, int size)
{
    (void)h;
    if (!data || size <= 0) return -1;
    memset(data, 0, size);
    pace_stereo(size);
    return ESP_CODEC_DEV_OK;
}

static int spk_write(const audio_codec_data_if_t *h, uint8_t *data, int size)
{
    (void)h; (void)data;
    // In a live call the SCO microphone already clocks the voice task.
    if (!plus2_hfp_busy() && size > 0) pace_stereo(size);
    return ESP_CODEC_DEV_OK;
}

static esp_err_t audio_init(esp_codec_dev_handle_t *spk, esp_codec_dev_handle_t *mic)
{
    ESP_LOGI(TAG, "local audio disabled: no PDM, buzzer low");
""" + s[s.index("    static const audio_codec_data_if_t spk_if ="):]
for name in ("spk_enable", "mic_enable"):
    s = swap(s, ".enable = " + name, ".enable = silent_enable")
assert not any(k in s for k in ("i2s_new_channel", "i2s_channel_", "s_mic_rx", "s_spk_tx"))
if local_audio:
    print("plus2_exclusive: local microphone and buzzer kept")
else:
    b.write_text(s)

h = m / "plus2_hfp.h"
h.write_text(h.read_text() + """
bool plus2_take_key(bool in_call);
""")
p = m / "plus2_hfp.c"
s = p.read_text()
s = swap(s, "static void event(", """
// Pass commands to the voice task. Drop stale requests and clear on disconnect.
static atomic_uint start_ms, sco_ms;
static atomic_bool stop_key;
static unsigned key_ms(void) { return (unsigned)(esp_timer_get_time()/1000); }
static bool selected_hf(const uint8_t *addr)
{
    return enabled && slc && plus2_route_get()==ROUTE_HFP && !memcmp(addr,peer,sizeof peer);
}
bool plus2_take_key(bool in_call)
{
    if(in_call) return atomic_exchange(&stop_key,false);
    unsigned t=atomic_exchange(&start_ms,0);
    return t && key_ms()-t<1500 && enabled && slc && !requested && plus2_route_get()==ROUTE_HFP;
}

static void event(""")
s = swap(s, "        hangups++;", """        hangups++;
        if(selected_hf(p->chup_rep.remote_addr) && requested) stop_key=true;""")
a = s.index("        if (p->vra_rep.value")
s = s[:a] + """        if(selected_hf(p->vra_rep.remote_addr)) {
            if(requested) stop_key=true;
            else if(p->vra_rep.value==ESP_HF_VR_STATE_ENABLED) {
                sco_ms=key_ms();
                start_ms=sco_ms;
                muse_state_nudge();
            } else start_ms=0;
        }
""" + s[s.index('        ESP_LOGI(TAG,"control assistant=', a):]
s = swap(s, "        slc=p->conn_stat.state==", """        start_ms=sco_ms=0;
        slc=p->conn_stat.state==""")
s = swap(s, "void plus2_hfp_call(bool active)\n{", """void plus2_hfp_call(bool active)
{
    start_ms=0;
    stop_key=false;""")
s = swap(s, "        requested=false;", """        if(requested && slc) esp_hf_ag_vra_control(peer,ESP_HF_VR_STATE_DISABLED);
        requested=false;""")
# IDF starts SCO itself on BVRA=1, sometimes before the voice task runs.
# Never capture until requested. Close an unclaimed stream on timeout.
s = swap(s, "if(!requested || !slc || !enabled ||",
         "if((!requested && (!sco_ms || key_ms()-sco_ms>=1500)) || !slc || !enabled ||")
s = swap(s, "    if(!requested || !enabled || !slc) {", """    if(!requested && sco_ms && key_ms()-sco_ms>=1500) {
        sco_ms=0;
        if(slc) esp_hf_ag_vra_control(peer,ESP_HF_VR_STATE_DISABLED);
        if(rate && slc) esp_hf_ag_audio_disconnect(peer);
    }
    if(!requested || !enabled || !slc) {""")
s = swap(s, "        esp_err_t e=esp_hf_ag_audio_connect(peer);", """        if(rate || (sco_ms && key_ms()-sco_ms<1500)) return;
        esp_err_t e=esp_hf_ag_audio_connect(peer);""")
s = swap(s, "    } else if(!rate && esp_timer_get_time()-since>8000000", """    } else if(!rate && sco_ms && key_ms()-sco_ms>=1500) {
        sco_ms=0;
        esp_hf_ag_audio_connect(peer);
    } else if(!rate && esp_timer_get_time()-since>8000000""")
s = swap(s, "        if(requested && slc) esp_hf_ag_vra_control", """        sco_ms=0;
        if(requested && slc) esp_hf_ag_vra_control""")
p.write_text(s)

p = m / "muse_voice.c"
s = swap(p.read_text(), "    if (c->hung_up && !c->give_up) {", """    if (!c->ptt && plus2_take_key(true)) c->hung_up = true;
    if (c->hung_up && !c->give_up) {""")
s = swap(s, "            claim_audio(false);", """            claim_audio(false);
            if (plus2_take_key(false)) {
                muse_state_set_asleep(false);
                set_resting(false);
                muse_wifi_power(MUSE_WIFI_FULL);
                if (muse_voice_call_ready() && !atomic_load(&s_shutdown)) {
                    s_press_input_epoch = muse_input_call_epoch();
                    s_press_mark = 0;
                    claim_audio(true);
                    atomic_store(&s_wifi_turn, true);
                    ESP_LOGI(TAG, "headset call start");
                    run_call(false, 0);
                    pre_reset();
                } else go_idle("Muse not ready");
                continue;
            }""")
p.write_text(s)
