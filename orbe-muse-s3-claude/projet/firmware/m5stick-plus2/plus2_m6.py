"""M6: tout-en-un tuned for the Shokz test of 2026-12-16.

Apply after plus2_allinone.py:  python3 plus2_m6.py <esp32 dir>

1. PSRAM for Muse: no offline note buffer (480 KB PSRAM per press, MAX_SECS 15
   at 16 kHz). The chat connection needs ~5 x 64 KB PSRAM right after the
   press; with Bluetooth in PSRAM there was not enough left ("connect failed:
   Out of memory"). A press now needs Muse reachable, which it does anyway
   when the headset is the only microphone.
2. SNN interrupt: while Muse listens/thinks/speaks (button held included) the
   Orbe already drops to 100 cells; it now also steps only one tick in four
   and skips the world model, so the call keeps the CPU.
3. Headset autopilot: once Wi-Fi is up (so the BLE phone setup is finished),
   the classic radio starts by itself, reconnects the first stored headset
   and routes Muse's microphone and voice to it over HFP. No serial command
   needed. `>headset=a` starts the same thing by hand.
4. No local microphone search: the HFP route is the default, so a press never
   records the silent internal codec when a headset is linked.
"""
from pathlib import Path
import os, re, sys

root = Path(sys.argv[1])
m = root / 'components/muse'


def edit(p, old, new, count=1):
    s = p.read_text()
    assert s.count(old) == count, (p, old, s.count(old))
    p.write_text(s.replace(old, new))


# 1. Offline notes off.
edit(m / 'muse_voice.c', '#define HOLD_NOTES 1',
     '#define HOLD_NOTES 0   /* plus2 M6: keep 480 KB PSRAM for the call */')

# 2. SNN interrupt while busy.
w = m / 'avatar/orb_worker.h'
edit(w, '        orb_budget_step(&budget,&brain,u,(uint32_t)(before/1000),busy);',
     '''        static unsigned quiet_tick;
        if(busy && (quiet_tick++ & 3)) {   /* M6: SNN interrupted, 1 tick in 4 */
            /* s25: keep the 100 ms period (a 20 ms nap here ran 1 tick in 1.6) */
            if(!xTaskDelayUntil(&start,pdMS_TO_TICKS(100))) vTaskDelay(1);
            continue;
        }
        orb_budget_step(&budget,&brain,u,(uint32_t)(before/1000),busy);''')
edit(w, '        world_observe(us);', '        if(!budget.limited) world_observe(us);')
# Headset autostart once Wi-Fi is up (phone setup finished).
edit(w, '        muse_voice_view_t call=muse_voice_call_view();',
     '''        static bool hs_auto;
        if(!hs_auto && muse_wifi_connected() && esp_timer_get_time()>20000000LL) {
            hs_auto=true;
            headset_command('a');
        }
        muse_voice_view_t call=muse_voice_call_view();''')
s = w.read_text()
if 'muse_wifi_connected(void)' not in s:
    w.write_text(s.replace('#include "orb_budget.h"', '#include "orb_budget.h"\nbool muse_wifi_connected(void);', 1))

# 3. Autopilot in headset.c.
h = m / 'headset.c'
edit(h, 'static bool restore_route;', 'static bool restore_route, autopilot;')
edit(h, '''        ready = e->a;
''', '''        ready = e->a;
        if (ready && autopilot) command('b', now);
''')
edit(h, '''            ESP_LOGI(TAG,"%u stored [%02x%02x]",i,peers[i][4],peers[i][5]);
        return;''', '''            ESP_LOGI(TAG,"%u stored [%02x%02x]",i,peers[i][4],peers[i][5]);
        if (autopilot && count) command('0', now);
        return;''')
edit(h, '''            retry = (retry_t){.enabled = true};
''', '''            retry = (retry_t){.enabled = true};
            if (autopilot && !restore_route && plus2_route_get()!=ROUTE_MUSIC && !play && !started) {
                ESP_LOGI(TAG, "autopilot: headset microphone and voice");
                plus2_route_set(ROUTE_HFP);
                plus2_hfp_select(target);
            }
''')
edit(h, "    if(!starting && (key=='s' || key=='b')) {",
     "    if(key=='a') { autopilot=true; key='b'; }\n    if(!starting && (key=='s' || key=='b')) {")
s = h.read_text()
s = s.replace('ESP_LOGI(TAG,"wait for ready then repeat scan");',
              'ESP_LOGI(TAG,"%s",autopilot?"autopilot: waiting for the radio":"wait for ready then repeat scan");', 1)
h.write_text(s)

# Console: accept a (autopilot) next to the existing keys.
i = m / 'muse_input.c'
s = i.read_text()
s2 = re.sub(r'strchr\("([0-9a-z]+)",line\[8\]\)',
            lambda k: f'strchr("{k.group(1) if "a" in k.group(1) else k.group(1) + "a"}",line[8])', s, count=1)
assert s2 != s or 'strchr("' in s
i.write_text(s2)
print('plus2_m6: notes off, SNN interrupt, headset autopilot')

# 5. Shokz OpenRun Pro 2: its button sends AT+BVRA=0 (seen 2026-12-16,
#    "control assistant=0"), not 1. Any voice-recognition toggle starts a call.
f = m / 'plus2_hfp.c'
edit(f, '''            else if(p->vra_rep.value==ESP_HF_VR_STATE_ENABLED) {
                sco_ms=key_ms();
                start_ms=sco_ms;
                muse_state_nudge();
            } else start_ms=0;''', '''            else {   /* M6: BVRA=0 or 1, the headset button either way */
                sco_ms=key_ms();
                start_ms=sco_ms;
                muse_state_nudge();
            }''')
print('plus2_m6: headset button starts a call (BVRA 0/1)')

# 6. Diagnostic: where Muse's call voice stops before the headset.
f = m / 'plus2_hfp.c'
edit(f, 'bool plus2_hfp_write(const int16_t *samples,size_t frames,int volume)\n{\n    if(!requested) return false;\n    if(!enabled || !rate || volume<=0) { flush=true; return true; }',
     '''static atomic_uint w_calls, w_frames, w_idle, w_off, w_mute, w_peak;
bool plus2_hfp_write(const int16_t *samples,size_t frames,int volume)
{
    atomic_fetch_add(&w_calls,1);
    for(size_t i=0;i<frames;i++) { unsigned a=samples[i]<0?-(int)samples[i]:samples[i]; if(a>atomic_load(&w_peak)) atomic_store(&w_peak,a); }
    if(!requested) { atomic_fetch_add(&w_idle,frames); return false; }
    if(!enabled || !rate) { atomic_fetch_add(&w_off,frames); flush=true; return true; }
    if(volume<=0) { atomic_fetch_add(&w_mute,frames); flush=true; return true; }
    atomic_fetch_add(&w_frames,frames);''')
edit(f, '''void plus2_hfp_stats(void)
{''', '''static atomic_uint w_calls, w_frames, w_idle, w_off, w_mute, w_peak;
void plus2_hfp_stats(void)
{
    ESP_LOGI(TAG,"diag speaker calls=%u pushed=%u not_in_call=%u no_sco=%u muted=%u in_peak=%u",
        (unsigned)w_calls,(unsigned)w_frames,(unsigned)w_idle,(unsigned)w_off,(unsigned)w_mute,(unsigned)w_peak);''')
s = f.read_text()
# declared twice above: keep the first (before stats), drop the second.
first = s.index('static atomic_uint w_calls')
second = s.index('static atomic_uint w_calls', first + 1)
s = s[:second] + s[second:].replace('static atomic_uint w_calls, w_frames, w_idle, w_off, w_mute, w_peak;\n', '', 1)
f.write_text(s)
print('plus2_m6: speaker diagnostic counters')

# 7. Push-to-talk notes through the headset, like yesterday with the internal
#    mic and buzzer: the M5 button opens the headset voice link (SCO) for the
#    note and its reply; it closes 120 s after Muse is idle again (next presses start at once).
f = m / 'plus2_hfp.c'
s = f.read_text()
s = s.replace('#include "plus2_hfp.h"', '#include "plus2_hfp.h"\n#include <stdatomic.h>\natomic_bool plus2_note_sco;', 1)
f.write_text(s)
v = m / 'muse_voice.c'
edit(v, 'static bool can_record(void)\n{', '''extern atomic_bool plus2_note_sco;
static bool can_record(void)
{
    if (plus2_route_get()==ROUTE_HFP && !plus2_hfp_busy()) {   /* M6: the headset mic for a note */
        plus2_hfp_call(true);
        atomic_store(&plus2_note_sco, true);
    }''')
w = m / 'avatar/orb_worker.h'
edit(w, '        static bool hs_auto;', '''        {   /* M6: close the note's headset link once Muse is idle */
            extern atomic_bool plus2_note_sco;
            void plus2_hfp_call(bool active);
            static int64_t idle_since;
            int64_t t=esp_timer_get_time();
            if(atomic_load(&plus2_note_sco) && mode==MUSE_MODE_IDLE) {
                if(!idle_since) idle_since=t;
                else if(t-idle_since>120000000LL) {
                    atomic_store(&plus2_note_sco,false);
                    plus2_hfp_call(false);
                    idle_since=0;
                }
            } else idle_since=0;
        }
        static bool hs_auto;''')
print('plus2_m6: push-to-talk notes through the headset')

# 8. Reply audio reached the headset path muted (diag 2026-12-16:
#    muted=395384, pushed=0, in_peak=29205): the local speaker's mute flag
#    also silenced the headset. The headset follows only the volume.
a = m / 'muse_audio.c'
edit(a, 'bool routed = headset_write(mono,n,mute ? 0 : muse_settings_volume());',
     'bool routed = headset_write(mono,n,(mute && !plus2_hfp_busy()) ? 0 : muse_settings_volume());')
print('plus2_m6: headset not muted by the local speaker flag')

# 9. Wideband speech (mSBC over HCI) loses data with Wi-Fi on the ESP32
#    (diag: tx lost=1245448 of 1350392 pushed, mic lost=298720; esp32.com
#    "HFP AG over HCI, outgoing SCO link drops data"). Narrowband CVSD, 8 kHz,
#    half the SCO traffic; the HFP code already resamples 8 kHz <-> 16 kHz.
board = root / 'devices/sdkconfig.muse-m5stack-stickc-plus2'
s = re.sub(r'^CONFIG_BT_HFP_WBS_ENABLE=.*\n', '', board.read_text(), flags=re.M)
board.write_text(s + "\n# plus2 M6: narrowband CVSD, mic only (replies go over A2DP)\nCONFIG_BT_HFP_WBS_ENABLE=n\n")
print('plus2_m6: HFP narrowband CVSD')

# 10. A note's reply was written unpaced (no SCO mic read clocks it outside a
#     call): 1 385 168 samples pushed for ~21 s of speech, tx lost 1 282 664.
#     Pace the speaker on the stereo clock unless a live call drives it.
b = m / 'boards/board_m5stack_stickc_plus2.c'
s = b.read_text()
old = '    if (!plus2_hfp_busy() && size > 0) pace_stereo(size);'
local_audio = os.environ.get('PLUS2_LOCAL_AUDIO') == '1'   # stock I2S paces itself
assert local_audio or s.count(old) == 1, 'pace anchor'
s = s.replace(old, '''    extern atomic_bool plus2_note_sco;
    if ((!plus2_hfp_busy() || atomic_load(&plus2_note_sco)) && size > 0) pace_stereo(size);''')
if '<stdatomic.h>' not in s: s = '#include <stdatomic.h>\n' + s
b.write_text(s)
print('plus2_m6: note replies paced')

# 11. Headset mic too hot: Muse adds its 30 dB mic gain on top of the
#     headset's own AGC (peak -0.3 dBFS). Scale the HFP mic by 1/4 (-12 dB).
f = m / 'plus2_hfp.c'
edit(f, '''    atomic_fetch_add(&consumed,n);
    for(unsigned i=0;i<n;i++)
        if(samples[i]>256''', '''    atomic_fetch_add(&consumed,n);
    for(unsigned i=0;i<n;i++) samples[i]/=4;   /* M6: -12 dB */
    for(unsigned i=0;i<n;i++)
        if(samples[i]>256''')
print('plus2_m6: headset mic -12 dB')

# 12. Muse's voice reached the headset at volume/4 (25 % at most, out_peak
#     6643 for ~26000 in): too weak to hear next to the full-scale chirp.
#     Send it at the Muse volume itself; the headset keeps its own AT+VGS level.
f = m / 'plus2_hfp.c'
edit(f, 'hf_push(&tx,samples,frames,1,(volume>100?100:volume)/4);',
     'hf_push(&tx,samples,frames,1,volume>100?100:volume);   /* M6: no /4 */')
print('plus2_m6: headset voice at full Muse volume')

# 13. Crackle ("comme un mauvais vinyle"): the SCO clock drains the reply
#     ring faster than the speaker refills it (tx short=959088), each underrun
#     a click. Bigger ring (150 ms) and a 50 ms prime before playing again.
q = m / 'hf_pcm.h'
edit(q, 'enum { HF_SAMPLES=1600 };', 'enum { HF_SAMPLES=2400 };   /* M6: 150 ms at 16 kHz */')
f = m / 'plus2_hfp.c'
edit(f, '''        unsigned n=hf_pop(&tx,buf,bytes/2,hz==8000?2:1);''', '''        static bool primed;
        unsigned level=HF_SAMPLES-hf_space(&tx);
        if(!primed && level<800) { memset(buf,0,bytes); return bytes; }   /* M6: 50 ms prime */
        primed=true;
        unsigned n=hf_pop(&tx,buf,bytes/2,hz==8000?2:1);
        if(n<bytes/2) primed=false;''')
print('plus2_m6: reply ring 150 ms with prime')

# 14. Replies over A2DP. The pre-recorded test that sounded clear went through
#     the A2DP queue (TESTS.md 16/12, 44.1 kHz, 0 rejected); SCO replies crackle
#     with Wi-Fi. A note now uses SCO (narrowband) for the mic only: when the
#     recording ends the SCO link closes and the reply streams over A2DP; the
#     HFP control link and ROUTE_HFP stay so the next press opens the mic again.
f = m / 'headset.c'
edit(f, "    if (key == 'p' && plus2_hfp_busy()) return;", """    if (key == 'r' && linked && selected && !play) {   /* M6: reply over A2DP, SLC kept */
        ESP_LOGI(TAG, "reply over A2DP");
        play = true;
        deadline = now + 10000000;
        if (started) begin_stream();
        else if (esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_CHECK_SRC_RDY) != ESP_OK) silence();
        return;
    }
    if (key == 'q') {   /* M6: free the radio for the mic */
        if (play || started) ESP_LOGI(TAG, "A2DP suspended for the mic");
        bool was = started;
        silence();
        if (was) ESP_ERROR_CHECK_WITHOUT_ABORT(esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_SUSPEND));
        return;
    }
    if (key == 'p' && plus2_hfp_busy()) return;""")
v = m / 'muse_voice.c'
edit(v, """    if (plus2_route_get()==ROUTE_HFP && !plus2_hfp_busy()) {   /* M6: the headset mic for a note */
        plus2_hfp_call(true);""", """    if (plus2_route_get()==ROUTE_HFP && !plus2_hfp_busy()) {   /* M6: the headset mic for a note */
        headset_command('q');
        plus2_hfp_call(true);""")
edit(v, '    ESP_LOGI(TAG, "recorded %.2fs%s:', """    if (atomic_exchange(&plus2_note_sco, false)) {   /* M6: mic done, reply over A2DP */
        plus2_hfp_call(false);
        headset_command('r');
    }
    ESP_LOGI(TAG, "recorded %.2fs%s:""")
v.write_text('#include <stdatomic.h>\n#include "headset.h"\nextern atomic_bool plus2_note_sco;\n' + v.read_text())
a = m / 'muse_audio.c'
edit(a, '(mute && !plus2_hfp_busy()) ? 0 : muse_settings_volume()',
     '(mute && plus2_route_get()==ROUTE_LOCAL) ? 0 : muse_settings_volume()')
print('plus2_m6: replies over A2DP, SCO for the mic only')

# 15. The 11-face shell turned locked to the neurons (same angle). Give it its
#     own free motion: counter-rotation at another speed plus a slow tumble
#     on a second axis; neurons keep the original spin.
sc = m / 'avatar/scene.h'
edit(sc, 'static void scene(float angle) {\n    float co=cosf(angle),si=sinf(angle),drift[11];',
'''static OrbPoint shell_at(float x,float y,float z,float tilt_c,float tilt_s,float co,float si) {
    float y2=y*tilt_c-z*tilt_s,z2=y*tilt_s+z*tilt_c;   /* M6: tumble */
    return project(x,y2,z2,co,si);
}
static void scene(float angle) {
    float co=cosf(angle),si=sinf(angle),drift[11];
    float sa=-.61f*angle+.45f*sinf(.23f*angle);          /* M6: shell spins the other way */
    float sco=cosf(sa),ssi=sinf(sa);
    float tilt=.38f*sinf(.17f*angle)+.22f*sinf(.41f*angle+1.3f);
    float tc=cosf(tilt),ts=sinf(tilt);''')
edit(sc, '        core[i]=project(.62f*v[0],.62f*v[1],.62f*v[2],co,si);',
         '        core[i]=shell_at(.62f*v[0],.62f*v[1],.62f*v[2],tc,ts,sco,ssi);')
edit(sc, '    for(int i=0;i<20;i++) nodes[i]=project(.62f*anchors[i][0],.62f*anchors[i][1],.62f*anchors[i][2],co,si);',
         '    for(int i=0;i<20;i++) nodes[i]=shell_at(.62f*anchors[i][0],.62f*anchors[i][1],.62f*anchors[i][2],tc,ts,sco,ssi);')
print('plus2_m6: shell turns freely, against the neurons')

# 16. Test 17/12 (section 14): A2DP fed (pcm=234760, dropped=0, no BT_OSI
#     error during replies) but nothing heard, while the HFP control link
#     stayed up. The path proven on 16/12 (M4.4, 'p') drops the HFP link
#     before A2DP. Do the same for the reply, bring the HFP link back 1.5 s
#     after Muse is idle ('v'), and count what reaches A2DP.
#     Mic: the headset's own samples clip (peak stuck at -12.3 dBFS after /4):
#     ask it to lower its mic gain (AT+VGM=8) and scale by 1/2 only.
f = m / 'headset.c'
edit(f, 'static atomic_uint format, rejected, received;',
     'static atomic_uint format, rejected, received;\nstatic atomic_uint a_in, a_nz, a_peak;   /* M6: what reached A2DP */')
edit(f, '    if(volume>100) volume=100;\n    int16_t block[64];', '''    if(volume>100) volume=100;
    atomic_fetch_add(&a_in,count);
    for(size_t i=0;i<count;i++) {
        unsigned a=src[i]<0?-(int)src[i]:src[i];
        if(a>256) atomic_fetch_add(&a_nz,1);
        if(a>atomic_load(&a_peak)) atomic_store(&a_peak,a);
    }
    int16_t block[64];''')
edit(f, '        ESP_LOGI(TAG, "reply over A2DP");', '''        ESP_LOGI(TAG, "reply over A2DP, HFP link released");
        plus2_hfp_cancel();''')
edit(f, "    if (key == 'q') {   /* M6: free the radio for the mic */", """    if (key == 'v') {   /* M6: reply done or new press: A2DP off, HFP link back */
        ESP_LOGI(TAG, "A2DP reply in=%u nonzero=%u peak=%u; HFP link back",
                 (unsigned)atomic_load(&a_in), (unsigned)atomic_load(&a_nz), (unsigned)atomic_load(&a_peak));
        atomic_store(&a_in,0); atomic_store(&a_nz,0); atomic_store(&a_peak,0);
        bool was = started;
        silence();
        if (was) ESP_ERROR_CHECK_WITHOUT_ABORT(esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_SUSPEND));
        if (selected && linked) plus2_hfp_select(target);
        return;
    }
    if (key == 'q') {   /* M6: free the radio for the mic */""")
f = m / 'plus2_hfp.c'
edit(f, 'atomic_bool plus2_note_sco;', 'atomic_bool plus2_note_sco, plus2_reply_a2dp;')
edit(f, '        ESP_LOGI(TAG,"connection=%d",p->conn_stat.state);', '''        ESP_LOGI(TAG,"connection=%d",p->conn_stat.state);
        if(slc) {   /* M6: the headset mic clips at its default gain */
            esp_err_t g=esp_hf_ag_volume_control(peer,ESP_HF_VOLUME_CONTROL_TARGET_MIC,8);
            ESP_LOGI(TAG,"headset mic gain 8/15 %s",esp_err_to_name(g));
        }''')
edit(f, 'for(unsigned i=0;i<n;i++) samples[i]/=4;   /* M6: -12 dB */',
        'for(unsigned i=0;i<n;i++) samples[i]/=2;   /* M6: -6 dB, headset mic gain lowered */')
v = m / 'muse_voice.c'
edit(v, '''        headset_command('q');
        plus2_hfp_call(true);''', '''        atomic_store(&plus2_reply_a2dp, false);
        headset_command('v');
        plus2_hfp_call(true);''')
edit(v, '''        plus2_hfp_call(false);
        headset_command('r');''', '''        plus2_hfp_call(false);
        atomic_store(&plus2_reply_a2dp, true);
        headset_command('r');''')
v.write_text('#include <stdatomic.h>\nextern atomic_bool plus2_reply_a2dp;\n' + v.read_text())
w = m / 'avatar/orb_worker.h'
edit(w, '''            } else idle_since=0;
        }
        static bool hs_auto;''', '''            } else idle_since=0;
            extern atomic_bool plus2_reply_a2dp;   /* M6: reply over, mic ready */
            void headset_command(char key);
            static int64_t reply_idle;
            if(atomic_load(&plus2_reply_a2dp) && mode==MUSE_MODE_IDLE) {
                if(!reply_idle) reply_idle=t;
                else if(t-reply_idle>1500000LL) {
                    atomic_store(&plus2_reply_a2dp,false);
                    headset_command('v');
                    reply_idle=0;
                }
            } else reply_idle=0;
        }
        static bool hs_auto;''')
print('plus2_m6: A2DP reply without the HFP link, mic gain 8/15')

# 17. Root cause of the crackle and lost HFP speech (IDF 6.0.3
#     bta_ag_sco.c, BTA_AG_SCO_CI_DATA_E): Bluedroid calls outgoing() in a
#     loop and stops only on a short return; BTM_WriteScoData queues up to 20
#     packets. outgoing() always returned a full packet, padding with zeros,
#     so every incoming packet filled the queue with silence between voice
#     fragments. Like the ESP-IDF hfp_ag example: return 0 unless a whole
#     packet of voice is ready, never pad.
f = m / 'plus2_hfp.c'
edit(f, '''        atomic_store(&tx.r,atomic_load(&tx.w));
        memset(buf,0,bytes);
    } else {''', '''        atomic_store(&tx.r,atomic_load(&tx.w));
        return 0;   /* M6: no filler packets */
    } else {''')
edit(f, '''        if(!primed && level<800) { memset(buf,0,bytes); return bytes; }   /* M6: 50 ms prime */
        primed=true;''', '''        unsigned need=(bytes/2)*(hz==8000?2:1);
        if(!primed && level<800) return 0;          /* M6: 50 ms prime */
        if(level<need) { primed=false; return 0; }  /* M6: never pad a packet */
        primed=true;''')
print('plus2_m6: HFP outgoing sends whole voice packets only')

# 18. Latencies, 2026-12-17 (logs m6ptt/m6a2dp/m6nb/m6pace2/m6call2/pair2).
#     a) A note's reply is text only (SDK start_tts: silence paces the
#        captions), so sections 14/16 streamed silence over A2DP and dropped
#        the HFP link after every note; the next press had to bring it back.
#        Undo that: the HFP link stays, SCO closes at the end of the recording.
#     b) Wi-Fi and SCO share the one radio: with SCO up a 93 KB note took
#        6.5 s to upload (0.1-0.3 s with SCO closed), a call's setup 12.6 s
#        (0.4 s without the headset) and the end-call got no answer in 10 s
#        (0.35 s once SCO was closed). SCO is now open only while audio flows:
#        a call opens it once live, a hang-up closes it at once (and the
#        "SCO lost" retry no longer reopens it during the hang-up).
#     c) A press waited HOLD_MS (250 ms) before asking for SCO, which then
#        took 0.03-2 s (Bluedroid puts the link in sniff after 7 s idle): the
#        first 0.6-1.2 s of a note were zeros. Ask for SCO at the press itself.
#        A tap or a wake that records nothing closes it after 2 s idle.
v = m / 'muse_voice.c'
edit(v, '''        atomic_store(&plus2_reply_a2dp, false);
        headset_command('v');
        plus2_hfp_call(true);''', '''        plus2_hfp_call(true);''')
edit(v, '''    if (atomic_exchange(&plus2_note_sco, false)) {   /* M6: mic done, reply over A2DP */
        plus2_hfp_call(false);
        atomic_store(&plus2_reply_a2dp, true);
        headset_command('r');
    }''', '''    if (atomic_exchange(&plus2_note_sco, false)) {   /* M6: mic done: SCO off before the upload */
        plus2_hfp_call(false);
    }''')
edit(v, '''static void note_press(const muse_input_event_t *ev)
{
    s_press_at_us = ev->at_us ? ev->at_us : esp_timer_get_time();
}''', '''static void note_press(const muse_input_event_t *ev)
{
    s_press_at_us = ev->at_us ? ev->at_us : esp_timer_get_time();
    if (plus2_route_get()==ROUTE_HFP && !plus2_hfp_busy()) {   /* M6: headset mic from the press, not after HOLD_MS */
        plus2_hfp_call(true);
        atomic_store(&plus2_note_sco, true);
    }
}''')
edit(v, '''    } else {
        plus2_hfp_call(true);
        muse_voice_call_start();
    }''', '''    } else {
        if (atomic_exchange(&plus2_note_sco, false)) plus2_hfp_call(false);   /* M6: the tap's early mic */
        muse_voice_call_start();   /* M6: SCO once live (setup 12.6 s with SCO up, 0.4 s without) */
    }''')
# A call from the headset button keeps SCO from the start: IDF opens it on
# BVRA=1 and the exclusive patch drops an unclaimed one after 1.5 s with a
# +BVRA: 0. Tonight's A/B: M5 button (SCO once live) vs headset button.
edit(v, '''                    ESP_LOGI(TAG, "headset call start");
                    run_call(false, 0);''', '''                    ESP_LOGI(TAG, "headset call start");
                    plus2_hfp_call(true);   /* M6: claim the SCO IDF opened for BVRA=1 */
                    run_call(false, 0);''')
edit(v, '''            case MUSE_VOICE_CALL_EV_READY:
                c.live = true;''', '''            case MUSE_VOICE_CALL_EV_READY:
                c.live = true;
                if (!ptt && !plus2_hfp_busy()) plus2_hfp_call(true);   /* M6: headset audio now */''')
edit(v, '''    if (c->hung_up && !c->give_up) {''', '''    if (c->hung_up && !c->ptt && plus2_hfp_busy()) plus2_hfp_call(false);   /* M6: SCO off before the end-call */
    if (c->hung_up && !c->give_up) {''')
w = m / 'avatar/orb_worker.h'
edit(w, '''                else if(t-idle_since>120000000LL) {''', '''                else if(t-idle_since>2000000LL) {   /* M6: a tap's early mic */''')
edit(w, '''            extern atomic_bool plus2_reply_a2dp;   /* M6: reply over, mic ready */
            void headset_command(char key);
            static int64_t reply_idle;
            if(atomic_load(&plus2_reply_a2dp) && mode==MUSE_MODE_IDLE) {
                if(!reply_idle) reply_idle=t;
                else if(t-reply_idle>1500000LL) {
                    atomic_store(&plus2_reply_a2dp,false);
                    headset_command('v');
                    reply_idle=0;
                }
            } else reply_idle=0;
''', '')
f = m / 'plus2_hfp.c'
edit(f, '            if(rate && requested && slc && enabled) sco_lost=true;',
        '            if(rate && requested && slc && enabled && !stop_key) sco_lost=true;   /* M6: not on a hang-up */')
print('plus2_m6: SCO only while audio flows, mic from the press, no A2DP note reply')

# 19. The autopilot tried once: a headset off at boot (page timeout, SDP
#     error 0x4, m6v/m6w logs) stayed unlinked until a console 'a'. Try again
#     every 60 s while Muse is idle and nothing is linked, dialing or
#     retrying; 'x' (explicit disconnect) stops the autopilot.
h = m / 'headset.c'
edit(h, '''bool headset_active(void) { return plus2_hfp_busy() || atomic_load(&format)!=0; }''',
'''bool headset_active(void) { return plus2_hfp_busy() || atomic_load(&format)!=0; }
bool headset_should_retry(void)   /* M6: autopilot on, radio up, nothing linked or pending */
{
    return autopilot && ready && !scanning && !dialing && !linked && !selected && !retry.at;
}''')
edit(h, '''    if (key=='x') {
        plus2_route_set(ROUTE_LOCAL);''', '''    if (key=='x') {
        autopilot = false;   /* M6: an explicit disconnect stops the retries */
        plus2_route_set(ROUTE_LOCAL);''')
w = m / 'avatar/orb_worker.h'
edit(w, '''            headset_command('a');
        }''', '''            headset_command('a');
        }
        {   /* M6: autopilot again every 60 s while no headset answers */
            bool headset_should_retry(void);
            static int64_t hs_retry;
            int64_t t=esp_timer_get_time();
            if(hs_auto && mode==MUSE_MODE_IDLE && headset_should_retry()) {
                if(!hs_retry) hs_retry=t;
                else if(t-hs_retry>60000000LL) { hs_retry=0; headset_command('a'); }
            } else hs_retry=0;
        }''')
print('plus2_m6: headset autopilot retries every 60 s')

# 20. Notes lost audio with the headset (m6nb: 14 x "mic backlog full",
#     0.27 s of 4.76 s; m6pace2: 45 x, 0.86 s of 4.96 s). The note goes up as
#     base64 (16 kHz PCM = 42.7 KB/s on the wire); with SCO up the Wi-Fi
#     carried 20-26 KB/s, so the 2 s compact backlog filled after ~3.4 s of
#     holding and the mic was dropped from there. 4 s of backlog: drops only
#     past ~7.7 s of holding, and section 18 closes SCO at the release, so the
#     backlog then leaves at full Wi-Fi speed. +64 KB of PSRAM, taken once at
#     boot (5 s cost 96 KB and left 99 KB free in a session: too tight on 2 MB;
#     the reply MP3 buffer can't pay for it, plus2_call.py already allocates
#     it only for TTS, which this SDK never opens). Plus a log of the upload
#     rate and backlog, for the coexistence tests.
c = m / 'muse_chat_session.cpp'
edit(c, '#define IN_BYTES (MIC_RATE * 2 * 2)        /* 2 s of mic backlog while connecting */',
        '#define IN_BYTES (MIC_RATE * 2 * 4)        /* M6: 4 s of mic backlog, for uploads slowed by SCO */')
edit(c, '''/* Base64-encodes the staged PCM into one body chunk; `last` pads and closes the request. */
static bool send_note_part(bool last)
{''', '''static int64_t s_up_us;   /* M6: start of the upload-rate log's current second */
static size_t s_up_sent;

/* Base64-encodes the staged PCM into one body chunk; `last` pads and closes the request. */
static bool send_note_part(bool last)
{''')
edit(c, '''    s_turn.body_sent += n;
    s_turn.note_len = 0;
    return send_body(s_turn.chat_id, s_turn.chunk, n, last);
}''', '''    s_turn.body_sent += n;
    s_turn.note_len = 0;
    bool ok = send_body(s_turn.chat_id, s_turn.chunk, n, last);
    int64_t t = now_us();
    if (last || t - s_up_us >= 1000000) {   /* M6: wire rate and what the mic has waiting */
        int ms = (int)((t - s_up_us) / 1000);
        size_t d = s_turn.body_sent - s_up_sent;
        ESP_LOGI(TAG, "note up: %u B in %d ms = %u KB/s, mic waiting %u KB%s", (unsigned)d, ms,
                 (unsigned)((uint64_t)d * 1000 / (ms > 0 ? ms : 1) / 1024),
                 (unsigned)(xStreamBufferBytesAvailable(s_in) / 1024), last ? ", last" : "");
        s_up_us = t;
        s_up_sent = s_turn.body_sent;
    }
    return ok;
}''')
edit(c, '''    s_turn.body_sent = head_len;
    if (!send_body(s_turn.chat_id, reinterpret_cast<const uint8_t *>(head), head_len, false)) {''',
'''    s_turn.body_sent = head_len;
    s_up_us = now_us();   /* M6: upload-rate log */
    s_up_sent = head_len;
    if (!send_body(s_turn.chat_id, reinterpret_cast<const uint8_t *>(head), head_len, false)) {''')
print('plus2_m6: 4 s note backlog, upload-rate log')

# 21. Calls over A2DP (17/12 evening): Muse's voice heard in the Shokz for the
#     first time, but very choppy. The A2DP ring (voice.c) held 100 ms and
#     the callback pulled from the first sample: the A2DP source task pulls in
#     bursts, later still when Wi-Fi holds the radio (coexistence), so the
#     ring ran dry and the gaps were filled with zeros. 500 ms of ring
#     (+12.8 KB PSRAM), and playback waits for 250 ms of head start, again
#     after each underrun. Underruns are counted on the `m` status line.
#     Volume: voice_pull took 12 dB off on top of the volume setting; 6 dB now.
v = m / 'voice.h'
edit(v, 'enum { VOICE_CAPACITY = 1600 }; // 100 ms of 16 kHz, signed mono PCM',
        'enum { VOICE_CAPACITY = 8000 }; // M6: 500 ms of 16 kHz, signed mono PCM')
edit(m / 'voice.c', '''        // Attenuate speech by 12 dB. Never change remote volume.
        int16_t sample = (a + delta / (int32_t)denom) / 4;''', '''        // M6: attenuate speech by 6 dB (was 12). Never change remote volume.
        int16_t sample = (a + delta / (int32_t)denom) / 2;''')
f = m / 'headset.c'
edit(f, 'static atomic_uint a_in, a_nz, a_peak;   /* M6: what reached A2DP */',
        '''static atomic_uint a_in, a_nz, a_peak;   /* M6: what reached A2DP */
static atomic_uint underruns;   /* M6: times the ring ran dry while playing */
static bool primed;             /* M6: A2DP callback only */
enum { PRIME = 4000 };          /* M6: 250 ms of head start at 16 kHz */''')
edit(f, '''    ESP_LOGI(TAG,"stage=%u link=%u audio=%u pcm=%u dropped=%u free=%u block=%u psram=%u",
        stage,link,audio,atomic_load(&received),atomic_load(&rejected),''',
        '''    ESP_LOGI(TAG,"stage=%u link=%u audio=%u pcm=%u dropped=%u under=%u free=%u block=%u psram=%u",
        stage,link,audio,atomic_load(&received),atomic_load(&rejected),atomic_load(&underruns),''')
edit(f, '''    if(bytes==-1 || atomic_exchange(&discard,false) || !f) {
        voice_flush(&stream);
        if(!dst || bytes<=0) return 0;
        memset(dst,0,bytes);
    } else {
        if(!dst || bytes<=0) return 0;
        voice_pull(&stream,dst,bytes,f>>2,f&3);
    }''', '''    if(bytes==-1 || atomic_exchange(&discard,false) || !f) {
        voice_flush(&stream);
        primed=false;
        if(!dst || bytes<=0) return 0;
        memset(dst,0,bytes);
    } else {
        if(!dst || bytes<=0) return 0;
        unsigned w=atomic_load(&stream.write), r=atomic_load(&stream.read);
        unsigned level=(w+2*VOICE_CAPACITY-r)%(2*VOICE_CAPACITY);
        if(!primed && level<PRIME) { memset(dst,0,bytes); return bytes; }   /* M6: head start */
        primed=true;
        size_t want=(size_t)bytes/(2*(f&3));
        if(voice_pull(&stream,dst,bytes,f>>2,f&3)<want) {   /* M6: ran dry: build the head start again */
            primed=false;
            atomic_fetch_add(&underruns,1);
        }
    }''')
print('plus2_m6: A2DP ring 500 ms, 250 ms head start, underrun count, -6 dB')

# 22. No SCO at all for now (17/12 evening, user's call): with the headset's
#     call channel open the Wi-Fi can't carry a call, while the A2DP route
#     (M5 microphone, Muse's voice in the headset's music channel) was heard.
#     The autopilot now opens that route on reconnect instead of the HFP
#     microphone. The headset's own button and mic stay unused until the
#     radio can carry both.
f = m / 'headset.c'
edit(f, '''                ESP_LOGI(TAG, "autopilot: headset microphone and voice");
                plus2_route_set(ROUTE_HFP);
                plus2_hfp_select(target);''', '''                ESP_LOGI(TAG, "autopilot: voice over A2DP, M5 microphone (no SCO)");
                command('p', now);   /* M6: ROUTE_MUSIC; the HFP link stays down */''')
print('plus2_m6: autopilot routes over A2DP, no SCO')


# 23. RAM during A2DP congestion (s22 log, t=242-310 s): the headset stalls
# (l2cab is_cong_cback_context), Bluedroid keeps up to 27 queued packets and
# allocates each one at BTC_MEDIA_AA_BUF_SIZE = 4096+16 bytes although a
# packet never carries more than the peer MTU (btc_a2dp_source.c:816). 26
# queued = 107 KB: PSRAM 116K -> 12K, internal 26K -> 9K, malloc failed.
# MTU-sized buffers: 1280+16 (payload stays capped by min(buffer, MTU)), so the
# same 27 packets take 35 KB at most. Kept above SPIRAM_MALLOC_ALWAYSINTERNAL
# (1024) so they still go to PSRAM first. The queue length (27) is untouched:
# the frame counter uses it too, and a lower value starves the encoder.
edit(root / 'CMakeLists.txt', '''        if(patched STREQUAL code)
            message(FATAL_ERROR "SBC backport not applied")
        endif()
''', r'''        if(patched STREQUAL code)
            message(FATAL_ERROR "SBC backport not applied")
        endif()
        # plus2 M6 s23: MTU-sized A2DP packet buffers (27 x 4112 B = 111 KB before).
        set(before_s23 "${patched}")
        string(REGEX REPLACE "(#define BTC_MEDIA_AA_BUF_SIZE[ ]+)\\(4096\\+16\\)" "\\1(1280+16)" patched "${patched}")
        if(patched STREQUAL before_s23)
            message(FATAL_ERROR "A2DP buffer size not applied")
        endif()
''')
print('plus2_m6: A2DP packet buffers 1296 B (was 4112)')


# 24. Radio time for Wi-Fi (17/12 evening). Muse's voice needs ~64 KB/s over
# Wi-Fi but only 12-15 KB/s get through while A2DP streams 44.1 kHz joint
# stereo at bitpool 53 (~41 KB/s of BT air time, nonstop, even in silence).
# (a) Ask the headset for SBC mono, bitpool <= 24 (~19 KB/s) right after the
#     link comes up: esp_a2d_source_set_pref_mcc (the stream endpoint route is
#     ignored without CONFIG_BT_A2DP_USE_EXTERNAL_CODEC). 'p' waits for the
#     answer (or 3 s). Muse's voice is 16 kHz mono anyway.
# (b) Park A2DP (suspend) after 3 s without Muse's voice and an empty ring;
#     the first voiced write resumes it (CHECK_SRC_RDY -> START), the 500 ms
#     ring and the 250 ms head start cover the restart.
h = m / 'headset.c'
edit(h, 'static bool primed;             /* M6: A2DP callback only */\n',
'''static bool primed;             /* M6: A2DP callback only */
static atomic_bool parked, resume_req, pref_done;   /* M6 s24 */
static atomic_uint last_voice_ms, parks;
static bool park_seen, resuming, pending_p;
static int64_t pref_until, resume_until;
static esp_a2d_conn_hdl_t a2d_hdl;
enum { S24_BITPOOL = 24, S24_IDLE_MS = 3000 };
static uint32_t now_ms(void) { return (uint32_t)(esp_timer_get_time() / 1000); }
''')
edit(h, '''        memcpy(e.addr, p->conn_stat.remote_bda, sizeof e.addr);
''', '''        memcpy(e.addr, p->conn_stat.remote_bda, sizeof e.addr);
        if (e.a == ESP_A2D_CONNECTION_STATE_CONNECTED) a2d_hdl = p->conn_stat.conn_hdl;
''')
edit(h, '        if (!e.a && !memcmp(e.addr, target, sizeof target)) headset_stop();\n',
        '        if (!e.a && !memcmp(e.addr, target, sizeof target) && !atomic_load(&parked)) headset_stop();\n')
edit(h, '''        e.b = p->media_ctrl_stat.status;
        break;
    default: return;''', '''        e.b = p->media_ctrl_stat.status;
        break;
    case ESP_A2D_SRC_SET_PREF_MCC_EVT:
        ESP_LOGI(TAG, "SBC mono request status=%d", p->a2d_set_pref_mcc_stat.set_status);
        atomic_store(&pref_done, true);
        return;
    default: return;''')
edit(h, '''    atomic_fetch_add(&a_in,count);
    for(size_t i=0;i<count;i++) {''', '''    atomic_fetch_add(&a_in,count);
    bool voiced=false;
    for(size_t i=0;i<count;i++) {''')
edit(h, '        if(a>256) atomic_fetch_add(&a_nz,1);\n',
        '        if(a>256) { atomic_fetch_add(&a_nz,1); voiced=true; }\n')
edit(h, '''        if(a>atomic_load(&a_peak)) atomic_store(&a_peak,a);
    }
''', '''        if(a>atomic_load(&a_peak)) atomic_store(&a_peak,a);
    }
    if(voiced) {   /* M6 s24: Muse speaks: keep A2DP up, or wake it */
        atomic_store(&last_voice_ms, now_ms());
        if(atomic_load(&parked)) atomic_store(&resume_req, true);
    }
''')
edit(h, '''static void silence(void)
{
    play = false;''', '''static void silence(void)
{
    atomic_store(&parked, false);
    atomic_store(&resume_req, false);
    park_seen = resuming = pending_p = false;
    play = false;''')
edit(h, 'static void command(int key, int64_t now);\n', '''static void command(int key, int64_t now);
static void request_p(int64_t now)   /* M6 s24: mono SBC first, then 'p' */
{
    esp_a2d_mcc_t mcc = {.type = ESP_A2D_MCT_SBC};
    mcc.cie.sbc_info.samp_freq = ESP_A2D_SBC_CIE_SF_44K;
    mcc.cie.sbc_info.ch_mode = ESP_A2D_SBC_CIE_CH_MODE_MONO;
    mcc.cie.sbc_info.block_len = ESP_A2D_SBC_CIE_BLOCK_LEN_16;
    mcc.cie.sbc_info.num_subbands = ESP_A2D_SBC_CIE_NUM_SUBBANDS_8;
    mcc.cie.sbc_info.alloc_mthd = ESP_A2D_SBC_CIE_ALLOC_MTHD_LOUDNESS;
    mcc.cie.sbc_info.min_bitpool = 2;
    mcc.cie.sbc_info.max_bitpool = S24_BITPOOL;
    atomic_store(&pref_done, false);
    if (a2d_hdl && esp_a2d_source_set_pref_mcc(a2d_hdl, &mcc) == ESP_OK) {
        ESP_LOGI(TAG, "SBC: asking mono, bitpool <= %d", S24_BITPOOL);
        pending_p = true;
        pref_until = now + 3000000;
    } else {
        ESP_LOGW(TAG, "SBC mono request not sent");
        command('p', now);
    }
}
''')
edit(h, "                command('p', now);   /* M6: ROUTE_MUSIC; the HFP link stays down */",
        "                request_p(now);   /* M6: ROUTE_MUSIC, mono SBC (s24); the HFP link stays down */")
edit(h, "                else if (plus2_route_get()==ROUTE_MUSIC) command('p',now);",
        "                else if (plus2_route_get()==ROUTE_MUSIC) request_p(now);")
edit(h, '''        started = e->a && linked && selected;
        if (!started) silence();''', '''        started = e->a && linked && selected;
        if (started && atomic_load(&parked)) {   /* M6 s24: back from a park */
            atomic_store(&parked, false);
            park_seen = resuming = false;
            ESP_LOGI(TAG, "A2DP resumed for Muse's voice");
            break;
        }
        if (!started && atomic_load(&parked)) { park_seen = true; break; }
        if (!started) silence();''')
edit(h, '''    if (key=='m') ESP_LOGI(TAG,"route=%u selected=%u retries=%u",plus2_route_get(),selected,retry.attempts);''',
'''    if (key=='m') ESP_LOGI(TAG,"route=%u selected=%u retries=%u parked=%u parks=%u",plus2_route_get(),selected,retry.attempts,
                           (unsigned)atomic_load(&parked),(unsigned)atomic_load(&parks));''')
edit(h, '''    if (retry.at && now >= retry.at) connect_selected(now);
''', '''    if (retry.at && now >= retry.at) connect_selected(now);
    if (pending_p && (atomic_load(&pref_done) || now >= pref_until)) {   /* M6 s24 */
        pending_p = false;
        command('p', now);
    }
    if (play && started && !atomic_load(&parked) && atomic_load(&format)) {
        unsigned w=atomic_load(&stream.write), r=atomic_load(&stream.read);
        unsigned level=(w+2*VOICE_CAPACITY-r)%(2*VOICE_CAPACITY);
        if (!level && now_ms() - atomic_load(&last_voice_ms) > S24_IDLE_MS) {
            atomic_store(&resume_req, false);
            park_seen = resuming = false;
            atomic_store(&parked, true);
            if (esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_SUSPEND) == ESP_OK) {
                atomic_fetch_add(&parks, 1);
                ESP_LOGI(TAG, "A2DP parked: Muse silent %d ms", S24_IDLE_MS);
            } else atomic_store(&parked, false);
        }
    }
    if (atomic_load(&parked) && park_seen && !resuming && atomic_load(&resume_req)) {
        atomic_store(&resume_req, false);
        resuming = true;
        resume_until = now + 5000000;
        if (esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_CHECK_SRC_RDY) != ESP_OK) silence();
    }
    if (resuming && now >= resume_until) {
        ESP_LOGW(TAG, "A2DP resume timeout");
        silence();
    }
''')
print('plus2_m6: SBC mono bitpool<=24, A2DP parked while Muse is silent')


# 25. Orbe (17/12 night, audit of the device logs).
#   - forecast.h v2 (esp32s3/avatar): hold, NLMS and an AR on each channel's
#     own changes, a model used only while 10% better than hold. Host bench,
#     MSE / hold: compute 0.750 -> 0.746, RAM 1.067 -> 1.003, PSRAM 1.069 ->
#     1.000 (v1 lost 152/153 memory windows on the device).
#   - Section 2 throttle fixed above (100 ms period kept).
#   - Redraw at 5 Hz while Muse listens, thinks or speaks: the SNN only steps
#     at 2.5 Hz then, and a frame costs ~15x an SNN step.
#   - A NaN level from Muse no longer freezes the input; view in PSRAM (-456 B
#     internal); active cells in the 12.8 s log line.
w = m / 'avatar/orb_worker.h'
px = m / 'avatar/muse_pixel.c'
edit(px, 'static OrbView view;', 'static ORB_RAM OrbView view;   /* M6 s25: -456 B internal */')
edit(px, '    int tick=pose->t-last>=.099f || pose->t<last;', """    int talk=pose->mode==MUSE_MODE_LISTENING || pose->mode==MUSE_MODE_THINKING ||
             pose->mode==MUSE_MODE_SPEAKING;   /* M6 s25: 5 Hz while busy */
    int tick=pose->t-last>=(talk ? .199f : .099f) || pose->t<last;""")
edit(w, '        float raw=muse_state_level();', """        float raw=muse_state_level();
        if(!isfinite(raw)) raw=0;   /* M6 s25: one NaN froze level forever */
        if(!isfinite(level)) level=0;""")
edit(w, '            ESP_LOGI("spykorbe","n=%u peak_us=%u pulse=%u",out.n,peak,out.pulse);', """            unsigned lit=0;
            for(unsigned i=0;i<out.n && i<200;i++) lit+=out.active[i]!=0;
            ESP_LOGI("spykorbe","n=%u peak_us=%u pulse=%u active=%u",out.n,peak,out.pulse,lit);""")
print('plus2_m6: Orbe forecast v2, 100 ms throttle, 5 Hz redraw while busy, NaN guard')


# 26. The Orbe talks (18/12, user's request: "je l'entends pas en BT", then "Oui,
#     dans s25"). ORBE V2 (memellm projects/orbe, lang-fr: 26 K params, Q4 weights
#     in flash, 9 KB context in PSRAM) writes French-looking babble while Muse rests
#     (40 s of calm); orbe_voice.h turns each character into a short sound (vowels
#     through two formants, noise for fricatives, gaps for plosives) sent to the
#     headset with headset_write(), as Muse's voice is, kept 300 ms ahead of the ring.
#     The text shows a word at a time as a caption hint. Muse always wins: listening,
#     thinking, speaking, a call or Wi-Fi voice flushes the babble at once. Without a
#     headset (or if it doesn't play for 3 s) the text still comes, at speech pace.
import shutil
src = Path(__file__).resolve().parent / 'main'
for name in ('orbe_talk.h', 'orbe_voice.h', 'orb_talk.h', 'orbe_v2_runtime.c',
             'orbe_v2_runtime.h', 'orbe_v2_weights.h'):
    shutil.copy(src / name, m / 'avatar' / name)
edit(m / 'CMakeLists.txt', '        list(APPEND srcs "avatar/muse_pixel.c")\n',
     '        list(APPEND srcs "avatar/muse_pixel.c")\n'
     '        list(APPEND srcs "avatar/orbe_v2_runtime.c")   # M6 s26: the Orbe talks\n')
w = m / 'avatar/orb_worker.h'
edit(w, '#include "headset.h"\n', '#include "headset.h"\n#include "orb_talk.h"   /* M6 s26 */\n')
edit(w, '        if(mode==MUSE_MODE_SPEAKING && muse_voice_reply_waiting()) mode=MUSE_MODE_IDLE;\n',
     '''        if(mode==MUSE_MODE_SPEAKING && muse_voice_reply_waiting()) mode=MUSE_MODE_IDLE;
        orb_talk_step(mode,call,&out);   /* M6 s26: babble while Muse rests */
''')
edit(m / 'headset.h', 'bool headset_active(void);\n',
     'bool headset_active(void);\nint headset_level(void);   /* M6 s26: samples queued for A2DP, -1 without a stream */\n')
h = m / 'headset.c'
h.write_text(h.read_text() + '''
int headset_level(void)   /* M6 s26 */
{
    if(!atomic_load(&format)) return -1;
    unsigned w=atomic_load(&stream.write), r=atomic_load(&stream.read);
    return (int)((w+2*VOICE_CAPACITY-r)%(2*VOICE_CAPACITY));
}
''')
print('plus2_m6: the Orbe talks (ORBE V2 babble in the headset while Muse rests)')
