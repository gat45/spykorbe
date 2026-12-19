"""Waveshare ESP32-S3-Touch-AMOLED-1.8: bring the Plus2 Orbe extras to the S3 build.

Apply after integrate.py, on the same disposable SDK tree:  python3 s3_18.py <sdk>/esp32
- Learned weights saved in NVS (spykorbe/brain1) and restored at boot, the device
  forecast and the memory statistics line: until now Plus2-only.
- Forecast scales PSRAM to the S3's 8 MB instead of the Plus2's 2 MB.
- The UI snapshot lives in PSRAM (-456 B internal RAM).
- The Orbe redraws at 5 Hz instead of 10 Hz while Muse listens, thinks or speaks.
The source tree is untouched: the Plus2 scripts edit the same strings.
"""
from pathlib import Path
import sys

av = Path(sys.argv[1]).resolve() / 'components/muse/avatar'

def edit(path, old, new, count=1):
    text = path.read_text()
    assert text.count(old) == count, f'{path.name}: {old!r} found {text.count(old)}x'
    path.write_text(text.replace(old, new))

px, mem = av / 'muse_pixel.c', av / 'orb_memory.h'
edit(px, '#include "muse_pixel.h"\n', '''#include "muse_pixel.h"
#ifdef ESP_PLATFORM
#include "sdkconfig.h"
#endif
#if defined(CONFIG_MUSE_BOARD_M5STACK_STICKC_PLUS2) || defined(CONFIG_MUSE_BOARD_WAVESHARE_S3_18)
#define ORB_DEVICE_EXTRAS 1   /* s3_18.py: memory, forecast and stats on the S3 too */
#else
#define ORB_DEVICE_EXTRAS 0
#endif
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
#define ORB_PSRAM_FULL 8388608.f
#else
#define ORB_PSRAM_FULL 2097152.f
#endif
''')
edit(px, '#ifdef CONFIG_MUSE_BOARD_M5STACK_STICKC_PLUS2\n', '#if ORB_DEVICE_EXTRAS\n', count=4)
edit(mem, '#ifdef CONFIG_MUSE_BOARD_M5STACK_STICKC_PLUS2\n', '#if ORB_DEVICE_EXTRAS\n')
edit(px, 'heap_caps_get_free_size(MALLOC_CAP_SPIRAM)/2097152.f)', 'heap_caps_get_free_size(MALLOC_CAP_SPIRAM)/ORB_PSRAM_FULL)')
edit(px, '(unsigned)(forecast.next[2]*2097152)', '(unsigned)(forecast.next[2]*ORB_PSRAM_FULL)')
edit(px, 'static OrbView view;', 'static ORB_RAM OrbView view;   /* s3_18.py: -456 B internal */')
edit(px, '    int tick=pose->t-last>=.099f || pose->t<last;', '''    int talk=pose->mode==MUSE_MODE_LISTENING || pose->mode==MUSE_MODE_THINKING ||
             pose->mode==MUSE_MODE_SPEAKING;   /* s3_18.py: 5 Hz while busy */
    int tick=pose->t-last>=(talk ? .199f : .099f) || pose->t<last;''')
print('s3_18: Orbe memory, forecast and stats on, PSRAM scale 8 MB, view in PSRAM, 5 Hz while busy')

# Hardware JEPA, phase 1 (collection): one hwj line per Orbe step (~10 Hz) for jepa.py.
# jepa_hw/hw_probe.h reads heap, PSRAM, Wi-Fi RSSI, IP packet counts and CPU idle; it changes
# no Muse behaviour. LWIP_STATS adds the packet counters (a few hundred bytes of internal RAM).
import shutil
for _n in ('hw_probe.h', 'sd_store.h', 'gov.h'):
    shutil.copy(Path(__file__).resolve().parent / 'jepa_hw' / _n, av / _n)
_ag = Path(__file__).resolve().parent / 'agent'
if (_ag / 'agent_weights.h').exists():   # the on-board agent, only once train_agent.py has exported it
    for _n in ('agent_infer.h', 'agent_weights.h'): shutil.copy(_ag / _n, av / _n)
    print('s3_18: on-board agent included (off until >orb.agent=on)')   # + microSD: mount, bench, hwj log
edit(px, '#include "orb_memory.h"\n', '#include "orb_memory.h"\n#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18\n#include "hw_probe.h"\n#include "gov.h"\n#endif\n')
edit(px, '        xQueueOverwrite(frames,&out);\n', '''        xQueueOverwrite(frames,&out);
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
        hwj_sample((int)(in.u[3]*MUSE_MODE_COUNT+.5f)-1,
                   (unsigned)((xTaskGetTickCount()-in.at)*portTICK_PERIOD_MS),us);   /* s3_18.py: JEPA data */
        orb_govern(in.u,out.rates,out.n,us,(unsigned)((xTaskGetTickCount()-in.at)*portTICK_PERIOD_MS),hwj.drx,hwj.dtx,0);
        orb_sd_sync(&brain);   /* learned state <-> /sdcard/orbe/state.bin */
#endif
''')

# Governor: the Orbe looks after its board. It reads its own forecast (forecast.h: next free
# internal RAM), the largest internal block and the scheduling lag, and goes lean before Muse
# runs short: only the 100-neuron population runs (no 200-neuron challenger, no growth) and it
# steps at 5 Hz. It grows back (the challenger may win again) after 5 s of margin. N therefore
# follows both need (the challenger must predict 2% better) and budget (RAM, CPU lag).
cx = av / 'cortex.h'
edit(cx, '// Never infer a one-step transition across sleep.', '''// s3_18.py governor: 0 = lean (no challenger, no 200-neuron population). Set by the worker.
static volatile unsigned orb_budget_ok=1;
static inline void orb_shrink(Orb *o) {   /* keep what the large population learned */
    if(!o->large) return;
    o->net[0]=o->net[1];
    memcpy(o->cells,o->cells+100,100*sizeof(OrbCell));
    o->large=0; o->phase=0;
}

// Never infer a one-step transition across sleep.''')
# Neuron levels for the small population: 100, 50 or 25 cells (orb_active). Each face keeps cells
# in proportion, at least one, so the eleven faces and their rates survive at every level.
edit(cx, 'static inline void orb_run(Orb *o, unsigned large, const float *u) {', """static volatile unsigned orb_active=100;   /* s3_18.py: 100, 50 or 25 (small population) */
static inline int orb_on(unsigned i) {
    static uint8_t rank[100], per_face[11], ready;
    if(!ready) {
        for(unsigned k=0;k<100;k++) rank[k]=per_face[orb_face[k]]++;
        ready=1;
    }
    unsigned f=orb_face[i];
    return rank[i] < (per_face[f]*orb_active+99)/100;
}
static inline void orb_run(Orb *o, unsigned large, const float *u) {""")
edit(cx, '    for(unsigned i=0;i<n;i++) count[orb_face[i]]++;', '    for(unsigned i=0;i<n;i++) if(large || orb_on(i)) count[orb_face[i]]++;')
edit(cx, '            OrbCell *z=&cell[i];\n', '            OrbCell *z=&cell[i];\n            if(!large && !orb_on(i)) { z->spike=0; z->v=0; continue; }   /* s3_18.py: resting cell */\n')
edit(cx, '        net->feature[f+1]=net->rates[f]=(float)hits[f]/(5*count[f]);', '        net->feature[f+1]=net->rates[f]=count[f] ? (float)hits[f]/(5*count[f]) : 0;')
edit(cx, '    if(o->pulse) o->pulse--;\n', '    if(o->pulse) o->pulse--;\n    if(!orb_budget_ok) orb_shrink(o);\n')
edit(cx, '    if(o->phase>=88) orb_run(o,other,u);', '    if(o->phase>=88 && orb_budget_ok) orb_run(o,other,u);')
edit(cx, '        if(!o->large && big<small*.98f) {', '        if(!o->large && orb_budget_ok && big<small*.98f) {')
edit(px, '    int tick=pose->t-last>=(talk ? .199f : .099f) || pose->t<last;', '''#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    if(!orb_budget_ok) talk=1;   /* s3_18.py governor: lean = 5 Hz */
#endif
    int tick=pose->t-last>=(talk ? .199f : .099f) || pose->t<last;''')

# The Orbe pauses while Muse shows the paired avatar (muse_ui.c says when), and keeps the screen
# for 3 s after the avatar's last frame, so a brief gap in the avatar does not bring the Orbe back.
edit(px, 'void muse_pixel_render(const muse_pose_t *pose) {\n    static int off=-1;\n', """void orb_avatar_seen(void);
static volatile TickType_t orb_avatar_tick;
static volatile int orb_avatar_any, orb_paused;
void orb_avatar_seen(void) { orb_avatar_tick=xTaskGetTickCount(); orb_avatar_any=1; }
void muse_pixel_render(const muse_pose_t *pose) {
    static int off=-1;
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    if(!orb_enabled || (!orb_behind && orb_avatar_any && (xTaskGetTickCount()-orb_avatar_tick)*portTICK_PERIOD_MS<3000)) {
        if(!orb_paused) {   /* s3_18.py: Muse avatar on screen, or >orb.enable=off: the Orbe rests */
            for(int i=0;i<192*192;i++) grid[i]=bg;
            revision++; orb_paused=1;
            ESP_LOGI("spykorbe","Orbe paused (%s)",orb_enabled?"Muse avatar":"orb.enable=off");
        }
        last=-1; return;
    }
    if(orb_paused) { orb_paused=0; dirty=1; ESP_LOGI("spykorbe","Orbe back"); }
#endif
""")
ui = av.parent / 'muse_ui.c'
edit(ui, '        s_avatar_visible = true;\n        render_builtin = false;\n', """        s_avatar_visible = true;
        render_builtin = false;
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
        { extern void orb_avatar_seen(void); orb_avatar_seen(); }   /* s3_18.py: Orbe pauses */
#endif
""")
# Orbe tools on Muse's USB console: >orb.status, >orb.gov=..., >orb.thresh=... (gov.h)
mi = av.parent / 'muse_input.c'
edit(mi, '    if (whole && s_console_hook && s_console_hook(line)) {', """#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    { extern bool orb_console(const char *line); if (whole && orb_console(line)) return true; }   /* s3_18.py */
#endif
    if (whole && s_console_hook && s_console_hook(line)) {""")
edit(px, '            orb_save(&brain);\n', '''#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
            if(!sd_ok)   /* s3_18.py: with a card, the state goes to the SD (gov.h), not NVS */
#endif
            orb_save(&brain);
''')
print('s3_18: world model (8 channels) + governor (gov.h), Orbe pauses under the Muse avatar, >orb.* console tools')
dev = Path(sys.argv[1]).resolve() / 'devices/sdkconfig.muse-waveshare-s3-18'
dev.write_text(dev.read_text() + '\n# s3_18.py: IP packet counters for the hardware JEPA probe\nCONFIG_LWIP_STATS=y\n'
              '# s3_18.py: live voice calls (tap = call, Muse speaks; hold = voice note)\nCONFIG_MUSE_REALTIME_VOICE=y\n'
              '# s3_18.py: the paired Muse avatar (Settings), the Orbe steps aside while it shows\nCONFIG_MUSE_AVATAR_SYNC=y\n')
print('s3_18: hardware JEPA probe (hwj lines, 10 Hz), LWIP_STATS on')

# Chip temperature for the probe: the muse component must link the temperature-sensor driver.
mc = av.parent / 'CMakeLists.txt'
edit(mc, 'esp_driver_pcnt efuse', 'esp_driver_pcnt esp_driver_tsens efuse')

# Motion on the 1.8: the same QMI8658 (0x6B) as the 1.75C. Muse's lift-to-wake and face-down quiet
# come to this board (Settings > Auto-sleep, both off until turned on). The driver checks the chip id
# and the feature stays off if the IMU does not answer.
edit(av.parent / 'Kconfig', 'bool "Lift to wake and face-down quiet (1.75C)"\n        depends on MUSE_BOARD_WAVESHARE_S3_175C\n',
     'bool "Lift to wake and face-down quiet (1.75C)"\n        depends on MUSE_BOARD_WAVESHARE_S3_175C || MUSE_BOARD_WAVESHARE_S3_18\n')
b18 = av.parent / 'boards/board_waveshare_s3_18.c'
edit(b18, '#include "bsp/esp-bsp.h"    /* first: the BSP\'s display.h doesn\'t include esp_err.h itself */\n',
     '#include "bsp/esp-bsp.h"    /* first: the BSP\'s display.h doesn\'t include esp_err.h itself */\n'
     '#if CONFIG_MUSE_MOTION_GESTURES\n#include "qmi8658_motion.h"   /* s3_18.py: the 1.8 has the 1.75C\'s IMU */\n'
     'static esp_err_t motion_enable(bool enable) { return muse_qmi8658_enable(bsp_i2c_get_handle(), enable); }\n#endif\n')
edit(b18, '    .read_power = muse_pmu_read_power,\n', '    .read_power = muse_pmu_read_power,\n'
     '#if CONFIG_MUSE_MOTION_GESTURES\n    .motion_enable = motion_enable,\n    .motion_read = muse_qmi8658_read,\n#endif\n')

# Internal RAM: the data cache from 64 to 32 KB gives 32 KB back to the internal heap (ESP-IDF docs).
# It is the governor's tightest resource (largest block 14-24 KB measured). Cost to measure: PSRAM
# data (LVGL, avatar, Muse's PSRAM heap) misses the cache more often.
dev.write_text(dev.read_text() + '# s3_18.py: lift-to-wake / face-down quiet on the 1.8 (QMI8658)\nCONFIG_MUSE_MOTION_GESTURES=y\n'
               '# s3_18.py: data cache 32 KB (+32 KB internal heap), measured against 64 KB\n'
               'CONFIG_ESP32S3_DATA_CACHE_32KB=y\n# CONFIG_ESP32S3_DATA_CACHE_64KB is not set\n')
print('s3_18: battery/temperature in hwj, motion (QMI8658) on the 1.8, data cache 32 KB')

# Speaker, louder and still clean (esp_codec_dev 1.5.11, es8311.c): the BSP declares a 5 V amp for a 3.3 V
# DAC, so es8311_set_vol subtracts 3.6 dB and the default curve (0..100 -> -50..0 dB) stops the DAC at
# -3.6 dB. The curve below ends at +3.6 dB: volume 100 drives the DAC to 0 dB (full scale, no digital
# gain above it). The speech chain (muse_spk_dsp: high-pass, 4:1 compressor +20 dB makeup, limiter at
# -1 dBFS), measured on the ESP-Mosaico, raises the loudness of speech without clipping; tune it live on
# this speaker with >spk.dsp=HPF,THR,RATIO,MAKEUP (or >spk.dsp=off), kept in NVS by Muse.
edit(b18, '    *spk = bsp_audio_codec_speaker_init();\n', '''    *spk = bsp_audio_codec_speaker_init();
    if (*spk) {   /* s3_18.py: volume 100 = DAC 0 dB (the BSP's 5 V amp compensation took 3.6 dB) */
        esp_codec_dev_vol_map_t map[2] = { { .vol = 0, .db_value = -46.4f }, { .vol = 100, .db_value = 3.6f } };
        esp_codec_dev_vol_curve_t curve = { .vol_map = map, .count = 2 };
        esp_codec_dev_set_vol_curve(*spk, &curve);   /* copied by the driver */
    }
''')
edit(b18, '    .audio_init = audio_init,\n', '    .audio_init = audio_init,\n    .speaker_speech_chain = true,   /* s3_18.py: speech compressor + limiter (>spk.dsp to tune) */\n')
edit(b18, '#include "bsp/esp-bsp.h"    /* first: the BSP\'s display.h doesn\'t include esp_err.h itself */\n',
     '#include "bsp/esp-bsp.h"    /* first: the BSP\'s display.h doesn\'t include esp_err.h itself */\n#include "esp_codec_dev.h"   /* s3_18.py: esp_codec_dev_set_vol_curve */\n')
print('s3_18: speaker curve to DAC 0 dB at volume 100, speech chain on the 1.8')

# The hardware probe must not stop when Muse stops asking the Orbe for frames (Muse avatar on screen,
# >orb.enable=off, screen asleep): measured 18/12, the hwj lines stopped 10 s after boot when the avatar
# loaded. Without a pose for 1 s, the worker samples the hardware alone (mode -1 in the hwj line).
edit(px, '        if(xQueueReceive(inputs,&in,portMAX_DELAY)!=pdTRUE) continue;\n', '''#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
        if(xQueueReceive(inputs,&in,pdMS_TO_TICKS(1000))!=pdTRUE) {   /* s3_18.py: no pose for 1 s */
            static const float still[11];
            hwj_sample(-1,0,0);
            if(seen) orb_govern(in.u,still,gov_n,0,0,hwj.drx,hwj.dtx,1);   /* world model + governor on the hardware alone */
            continue;
        }
#else
        if(xQueueReceive(inputs,&in,portMAX_DELAY)!=pdTRUE) continue;
#endif
''')
print('s3_18: hardware probe, world model and governor at 1 Hz while the Orbe gets no pose (avatar, orb.enable=off, sleep)')


# The Orbe's particles behind the Muse avatar, animated. muse_avatar_render.c fills what is not avatar
# with one colour; with muse_avatar_bg_dst it keeps what is already in the strip instead, and muse_ui.c
# first draws the Orbe there. The white matte (Muse option) makes a uniform white avatar background
# transparent, so the particles show around the character, not only in the margins. While the avatar
# shows, the Orbe keeps stepping (muse_pixel_render) and the canvas redraws when it changes, with the
# avatar's cheaper three-phase filter. >orb.behind=off restores the pause; >orb.enable=off stops all.
ar = av.parent / 'muse_avatar_render.c'
edit(ar, 'static uint16_t sample(const uint16_t *row,int x,const uint16_t *base,const uint8_t *alpha,uint16_t bg) {',
     'bool muse_avatar_bg_dst;   /* s3_18.py: keep the strip\'s pixels (the Orbe) as the background */\n'
     '#define MUSE_BG (muse_avatar_bg_dst ? row[x-x0] : background)\n'
     'static uint16_t sample(const uint16_t *row,int x,const uint16_t *base,const uint8_t *alpha,uint16_t bg) {')
edit(ar, '            for(int x=x0;x<=x1;x++)row[x-x0]=background;\n',
     '            if(!muse_avatar_bg_dst) for(int x=x0;x<=x1;x++)row[x-x0]=background;\n')
edit(ar, '        for(int x=x0;x<start;x++)row[x-x0]=background;\n        for(int x=stop+1;x<=x1;x++)row[x-x0]=background;\n',
     '        if(!muse_avatar_bg_dst) {\n        for(int x=x0;x<start;x++)row[x-x0]=background;\n'
     '        for(int x=stop+1;x<=x1;x++)row[x-x0]=background;\n        }\n')
_txt = ar.read_text()
assert _txt.count('alpha,background)') >= 7, _txt.count('alpha,background)')
ar.write_text(_txt.replace('alpha,background)', 'alpha,MUSE_BG)'))
edit(av.parent / 'muse_avatar_render.h', 'bool muse_avatar_blit_transform(',
     'extern bool muse_avatar_bg_dst;   /* s3_18.py */\nbool muse_avatar_blit_transform(')

ui = av.parent / 'muse_ui.c'
edit(ui, '        if (s_strips[i] == dsc->user_data && s_strip_images[i]) {\n#if CONFIG_MUSE_AVATAR_WHITE_MATTE\n',
     '        if (s_strips[i] == dsc->user_data && s_strip_images[i]) {\n'
     '#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18\n'
     '            { extern int orb_behind_avatar(void);   /* s3_18.py: the Orbe first, the avatar over it */\n'
     '              if (orb_behind_avatar()) {\n'
     '                  muse_pixel_scale((uint16_t *)buf->data, buf->header.stride / sizeof(uint16_t), full->x1, full->x2, y1, y2);\n'
     '                  muse_avatar_bg_dst = true;\n'
     '              } }\n'
     '#endif\n'
     '#if CONFIG_MUSE_AVATAR_WHITE_MATTE\n')
edit(ui, '                                        buf->header.stride / sizeof(uint16_t),full->x1,full->x2,y1,y2);\n#endif\n            break;\n',
     '                                        buf->header.stride / sizeof(uint16_t),full->x1,full->x2,y1,y2);\n#endif\n'
     '            muse_avatar_bg_dst = false;\n            break;\n')
edit(ui, '        muse_avatar_filter_t filter=MUSE_AVATAR_BILINEAR;\n',
     '        muse_avatar_filter_t filter=MUSE_AVATAR_BILINEAR;\n'
     '#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18\n'
     '        { extern int orb_behind_avatar(void); if (orb_behind_avatar()) filter=MUSE_AVATAR_FAST_SMOOTH; }   /* s3_18.py */\n'
     '#endif\n')
_old = ('    if (render_builtin && (!muse_board->epaper || mode != s_last_epaper_pose)) {\n'
        '        muse_pixel_render(&pose);\n        invalidate_muse();\n        s_last_epaper_pose = mode;\n    }\n')
edit(ui, _old, _old +
     '#if defined(CONFIG_MUSE_BOARD_WAVESHARE_S3_18) && CONFIG_MUSE_AVATAR_SYNC\n'
     '    else if (s_avatar_visible) {   /* s3_18.py: the Orbe animates behind the avatar */\n'
     '        extern int orb_behind_avatar(void);\n'
     '        extern unsigned orb_revision(void);\n'
     '        if (orb_behind_avatar()) {\n'
     '            unsigned r = orb_revision();\n'
     '            muse_pixel_render(&pose);\n'
     '            if (orb_revision() != r) invalidate_muse();\n'
     '        }\n'
     '    }\n'
     '#endif\n')
dev.write_text(dev.read_text() + '# s3_18.py: uniform white avatar backgrounds become transparent (the Orbe shows behind)\n'
               'CONFIG_MUSE_AVATAR_WHITE_MATTE=y\n')
print('s3_18: Orbe particles animated behind the Muse avatar (white matte, >orb.behind=on|off)')


# Muse's own face beside the Orbe. Muse builds either its default face (avatar/muse_pixel.c at the top of
# the tree) or a custom one (components/muse/avatar/), never both: with the Orbe in, choosing Muse's
# built-in avatar showed the Orbe, and there was nothing to switch off (measured 18/12: >avatar said
# "builtin", no Orbe pause). The default face is now compiled too, under muse_face_* names, and the
# Orbe's public functions hand over to it while >orb.enable=off (kept on the SD). Then the Orbe does
# not step at all: no pose reaches its worker, only the 1 Hz hardware probe runs.
import re as _re
_face = (Path(sys.argv[1]).resolve() / 'avatar/muse_pixel.c').read_text()
_names = ('render', 'scale', 'set_size', 'set_background', 'accent', 'working_accent', 'cell_rgb565')
_face, _n = _re.subn(r'\bmuse_pixel_(%s)\b' % '|'.join(_names), r'muse_face_\1', _face)
assert _n >= 7, _n
_face = ('/* s3_18.py: Muse\'s default face, renamed so it lives beside the Orbe (muse_pixel.c hands over). */\n'
         '#define MUSE_PIXEL_RING_CACHE 0   /* as Muse builds it without BLE gadget audio: no 1 KB internal RAM */\n'
         + _face.replace('#include "muse_pixel.h"\n', '#include "muse_pixel.h"\n'
         'uint32_t muse_face_accent(muse_mode_t mode);\nuint32_t muse_face_working_accent(void);\n'
         'void muse_face_render(const muse_pose_t *pose);\nuint16_t muse_face_cell_rgb565(int x, int y);\n'
         'void muse_face_set_size(int px);\nvoid muse_face_scale(uint16_t *dst, int stride_px, int x0, int x1, int y0, int y1);\n'
         'void muse_face_set_background(uint32_t rgb);\n', 1))
(av / 'muse_face.c').write_text(_face)
edit(av.parent / 'CMakeLists.txt', 'list(APPEND srcs "avatar/muse_pixel.c")', 'list(APPEND srcs "avatar/muse_pixel.c" "avatar/muse_face.c")')

edit(px, 'uint32_t muse_pixel_accent(muse_mode_t mode) {\n', '''uint32_t muse_face_accent(muse_mode_t mode);
uint32_t muse_face_working_accent(void);
void muse_face_render(const muse_pose_t *pose);
uint16_t muse_face_cell_rgb565(int x, int y);
void muse_face_set_size(int px);
void muse_face_scale(uint16_t *dst, int stride_px, int x0, int x1, int y0, int y1);
void muse_face_set_background(uint32_t rgb);
uint32_t muse_pixel_accent(muse_mode_t mode) {
    if(!orb_enabled) return muse_face_accent(mode);   /* s3_18.py: Muse's face */
''')
edit(px, 'uint32_t muse_pixel_working_accent(void) { return orb_rgb[8]; }',
     'uint32_t muse_pixel_working_accent(void) { return orb_enabled ? orb_rgb[8] : muse_face_working_accent(); }')
edit(px, 'void muse_pixel_set_background(uint32_t rgb) {\n', 'void muse_pixel_set_background(uint32_t rgb) {\n    muse_face_set_background(rgb);\n')
edit(px, 'void muse_pixel_set_size(int px) {\n', 'void muse_pixel_set_size(int px) {\n    muse_face_set_size(px);\n')
edit(px, 'uint16_t muse_pixel_cell_rgb565(int x,int y) {\n', 'uint16_t muse_pixel_cell_rgb565(int x,int y) {\n    if(!orb_enabled) return muse_face_cell_rgb565(x,y);\n')
edit(px, 'unsigned orb_revision(void) { return revision; }', 'unsigned orb_revision(void) { return orb_enabled ? revision : 0; }   /* 0: Muse redraws its face as usual */')
edit(px, 'void muse_pixel_scale(uint16_t *dst,int stride_px,int x0,int x1,int y0,int y1) {\n',
     'void muse_pixel_scale(uint16_t *dst,int stride_px,int x0,int x1,int y0,int y1) {\n'
     '    if(!orb_enabled) { muse_face_scale(dst,stride_px,x0,x1,y0,y1); return; }\n')
# The pause branch: off now means Muse's face, not an empty screen.
edit(px, '''    if(!orb_enabled || (!orb_behind && orb_avatar_any && (xTaskGetTickCount()-orb_avatar_tick)*portTICK_PERIOD_MS<3000)) {
        if(!orb_paused) {   /* s3_18.py: Muse avatar on screen, or >orb.enable=off: the Orbe rests */
            for(int i=0;i<192*192;i++) grid[i]=bg;
            revision++; orb_paused=1;
            ESP_LOGI("spykorbe","Orbe paused (%s)",orb_enabled?"Muse avatar":"orb.enable=off");
        }
        last=-1; return;
    }
    if(orb_paused) { orb_paused=0; dirty=1; ESP_LOGI("spykorbe","Orbe back"); }
''', '''    if(!orb_enabled) {   /* s3_18.py: >orb.enable=off, Muse's own face, the Orbe does not step */
        if(orb_paused!=2) { orb_paused=2; ESP_LOGI("spykorbe","Orbe off: Muse face"); }
        muse_face_render(pose); last=-1; return;
    }
    if(!orb_behind && orb_avatar_any && (xTaskGetTickCount()-orb_avatar_tick)*portTICK_PERIOD_MS<3000) {
        if(orb_paused!=1) {   /* the paired avatar on screen and >orb.behind=off: the Orbe rests */
            for(int i=0;i<192*192;i++) grid[i]=bg;
            revision++; orb_paused=1;
            ESP_LOGI("spykorbe","Orbe paused (Muse avatar)");
        }
        last=-1; return;
    }
    if(orb_paused) { orb_paused=0; dirty=1; revision++; ESP_LOGI("spykorbe","Orbe back"); }
''')
# Switching between the Orbe and Muse's face redraws the whole canvas once (integrate.py's hook).
edit(ui, '    unsigned revision = orb_revision();\n    if (revision) {\n',
     '    unsigned revision = orb_revision();\n'
     '    static int was_orb = -1;   /* s3_18.py: Orbe <-> Muse face */\n'
     '    if ((revision != 0) != was_orb) { was_orb = revision != 0; s_cells_valid = false; lv_obj_invalidate(s_canvas); return; }\n'
     '    if (revision) {\n')
print("s3_18: Muse's own face built in, shown with >orb.enable=off (the Orbe stops)")

# Muse's accelerometer for the Orbe's world model: the last sample Muse's motion task read (no second
# I2C reader). Zero while Muse's motion is off (Settings: lift to wake or face-down quiet turns it on).
mm = av.parent / 'muse_motion.c'
mm.write_text(mm.read_text() + '''
/* s3_18.py: last accelerometer sample in mg, zeros while motion is off (hw_probe.h reads it) */
bool muse_motion_accel(int out[3]);
bool muse_motion_accel(int out[3])
{
    bool on = atomic_load(&s_active);
    out[0] = on ? atomic_load(&s_x) : 0; out[1] = on ? atomic_load(&s_y) : 0; out[2] = on ? atomic_load(&s_z) : 0;
    return on;
}
''')
print('s3_18: accelerometer shared with the Orbe (muse_motion_accel)')

# Orbe visuals (19/12): three layers turning their own way, a wave from the centre at each burst of
# spikes (inward while Muse listens), a glow that follows Muse's voice level (the Orbe's mouth),
# 25 fps drawing while the neurons stay at 10 Hz, and a bilinear enlargement of the 192 px grid.
# The governor's lean level (calls, low RAM) falls back to 10 Hz drawing and the plain enlargement.
sc = av / 'scene.h'
edit(sc, 'static inline void light_at(int x,int y,uint16_t c,unsigned alpha) {', '''/* s3_18.py visuals: set by muse_pixel_render each frame. A silent cortex still stays still. */
static float orb_speed, orb_spin2, orb_spin3, orb_voice, orb_wave[4];
static int orb_inward;
static OrbPoint project_tilt(float x,float y,float z,float co,float si,float ct,float st) {
    return project(x,y*ct-z*st,y*st+z*ct,co,si);
}
static inline void light_at(int x,int y,uint16_t c,unsigned alpha) {''')
edit(sc, 'static void scene(float angle) {\n', '''static void ring(int r,uint16_t c,unsigned a) {   /* s3_18.py: one-pixel circle around the centre */
    if(r<2 || !a) return;
    int bound=(int)(r*.70710678f)+1;
    for(int y=0;y<=bound;y++) {
        int x=(int)roundf(sqrtf((float)(r*r-y*y)));
        light_at(96+x,94+y,c,a); light_at(96-x,94+y,c,a); light_at(96+x,94-y,c,a); light_at(96-x,94-y,c,a);
        light_at(96+y,94+x,c,a); light_at(96-y,94+x,c,a); light_at(96+y,94-x,c,a); light_at(96-y,94-x,c,a);
    }
}
static void scene(float angle) {
    float co2=cosf(orb_spin2),si2=sinf(orb_spin2),co3=cosf(orb_spin3),si3=sinf(orb_spin3);
''')
edit(sc, '            unsigned a=(unsigned)(d*d)/420000u;\n',
         '            unsigned a=(unsigned)(d*d)/420000u*(256+(unsigned)(orb_voice*200))/256;   /* s3_18.py: breathes with the voice */\n')
edit(sc, 'halo[i]=project(p[0]/27.f,p[1]/27.f,p[2]/27.f,co,si);',
         'halo[i]=project_tilt(p[0]/27.f,p[1]/27.f,p[2]/27.f,co2,si2,.97f,-.24f);   /* s3_18.py: counter-rotating cloud */')
edit(sc, 'nodes[i]=project(.62f*anchors[i][0],.62f*anchors[i][1],.62f*anchors[i][2],co,si);',
         'nodes[i]=project_tilt(.62f*anchors[i][0],.62f*anchors[i][1],.62f*anchors[i][2],co3,si3,.88f,.47f);   /* s3_18.py: tilted, faster */')
edit(sc, '    if(view.pulse) {\n        int radius=92-6*view.pulse;', '''    /* s3_18.py: spike waves, brightest near the centre, fading as they reach the rim. */
    for(int k=0;k<4;k++) if(orb_wave[k]>0) {
        int r=(int)orb_wave[k];
        unsigned a=(unsigned)(170*(1-orb_wave[k]/97.f));
        ring(r-1,color[dominant],a/2); ring(r,color[dominant],a); ring(r+1,color[dominant],a/2);
        ring(r,0xffff,a/3);
    }
    /* s3_18.py: Muse's voice level as a halo at the rim (the other faces move a mouth). */
    if(orb_voice>.03f) {
        int r=74+(int)(16*orb_voice);
        unsigned a=(unsigned)(40+170*orb_voice);
        for(int k=-3;k<=3;k++) ring(r+k,color[dominant],a*(4-(k<0?-k:k))/4);
        ring(r,0xffff,a/2);
    }
    if(view.pulse) {
        int radius=92-6*view.pulse;''')

edit(px, '    if(!dirty && sleeping==off && (sleeping || !tick)) return;\n', '''    static float frame_t=-1;   /* s3_18.py: drawing at 25 fps, neuron steps unchanged */
    int frame=pose->t-frame_t>=(orb_budget_ok ? .035f : .095f) || pose->t<frame_t;   /* 19/12 g: lean draws at 10 fps, neurons stay at 5 Hz */
    if(!dirty && sleeping==off && (sleeping || !(tick || frame))) return;
''')
edit(px, '    if(sleeping) { last=-1; return; }\n', '    if(sleeping) { last=-1; frame_t=-1; return; }\n')
edit(px, '''        angle+=dt*(sqrtf(view.potential)+3.f*sqrtf(activity/11.f));
        if(angle>6.283185f) angle-=6.283185f;
    }
    scene(angle);
}''', '''        (void)dt;
        orb_speed=sqrtf(view.potential)+3.f*sqrtf(activity/11.f);
        static float wave_t=-1;
        unsigned spikes=0;
        for(unsigned i=0;i<view.n;i++) spikes+=view.active[i]!=0;
        if(spikes>=2+view.n/25 && (pose->t-wave_t>=.25f || pose->t<wave_t)) {   /* a burst: one wave */
            for(int k=0;k<4;k++) if(orb_wave[k]<=0) { orb_wave[k]=orb_inward?95.f:8.f; break; }
            wave_t=pose->t;
        }
    }
    float fdt=frame_t<0 || pose->t<frame_t ? 0 : fminf(.2f,pose->t-frame_t);
    frame_t=pose->t;
    angle+=fdt*orb_speed;           if(angle>6.283185f) angle-=6.283185f;
    orb_spin2-=fdt*.7f*orb_speed;   if(orb_spin2<0) orb_spin2+=6.283185f;
    orb_spin3+=fdt*1.3f*orb_speed;  if(orb_spin3>6.283185f) orb_spin3-=6.283185f;
    float voice=pose->mode==MUSE_MODE_SPEAKING || pose->mode==MUSE_MODE_LISTENING ? orb_clip(pose->level) : 0;
    orb_voice+=(voice-orb_voice)*fminf(1.f,fdt*12.f);
    orb_inward=pose->mode==MUSE_MODE_LISTENING;
    for(int k=0;k<4;k++) if(orb_wave[k]>0) {
        orb_wave[k]+=(orb_inward?-110.f:110.f)*fdt;
        if(orb_wave[k]>96 || orb_wave[k]<6) orb_wave[k]=0;
    }
    int64_t t0=esp_timer_get_time();
    scene(angle);
    static unsigned frames, cost_sum, cost_max;
    static int64_t report_at;
    unsigned cost=(unsigned)(esp_timer_get_time()-t0);
    frames++; cost_sum+=cost; if(cost>cost_max) cost_max=cost;
    if(t0>=report_at) {
        if(report_at) ESP_LOGI("spykorbe","draw: %u frames/10s scene avg=%uus max=%uus scale=%uus/s%s",
                               frames,cost_sum/frames,cost_max,orb_scale_us/10,orb_budget_ok?" smooth":" plain");
        report_at=t0+10000000LL; frames=cost_sum=cost_max=0; orb_scale_us=0;
    }
}''')
edit(px, 'static int mapped_px;\n', '''static int mapped_px;
static uint8_t lerp_at[512], lerp_w[512];   /* s3_18.py: bilinear geometry, set with the size (internal RAM) */
static volatile unsigned orb_scale_us;
''')
edit(px, '    for(int i=0;i<size_px;i++) sample_at[i]=(i*192)/size_px;\n', '''    for(int i=0;i<size_px;i++) sample_at[i]=(i*192)/size_px;
    for(int i=0;i<size_px;i++) {
        float s=(i+.5f)*192.f/size_px-.5f;
        int lo=s<0 ? 0 : (int)s;
        if(lo>191) lo=191;
        int w=(int)((s-lo)*32+.5f);
        lerp_at[i]=(uint8_t)lo; lerp_w[i]=(uint8_t)(w<0 ? 0 : w>31 ? 31 : w);
    }
''')
edit(px, '    if(!orb_enabled) { muse_face_scale(dst,stride_px,x0,x1,y0,y1); return; }\n', '''    if(!orb_enabled) { muse_face_scale(dst,stride_px,x0,x1,y0,y1); return; }
    if(orb_budget_ok && size_px==mapped_px && x0>=0 && y0>=0 && x1<size_px && y1<size_px) {
        int64_t t0=esp_timer_get_time();   /* s3_18.py: bilinear, RGB565 spread over 32 bits */
        /* Each source row is interpolated across once per strip (measured 19/12: 4 taps per pixel
           straight from PSRAM cost ~30 ms a frame). Per call, on the stack: LVGL decodes with two
           draw threads at once. Row r sits in slot r&1, so rows r and r+1 never share a slot. */
        uint16_t hrow[2][512];
        int hsrc[2]={-1,-1}, w=x1-x0+1;
        for(int y=y0;y<=y1;y++,dst+=stride_px) {
            int r0=lerp_at[y],r1=r0<191?r0+1:191;
            unsigned wy=lerp_w[y];
            for(int pass=0;pass<2;pass++) {
                int r=pass?r1:r0, slot=r&1;
                if(hsrc[slot]==r) continue;
                const uint16_t *a=grid+r*192;
                uint16_t *h=hrow[slot];
                for(int x=x0;x<=x1;x++) {
                    int c0=lerp_at[x],c1=c0<191?c0+1:191;
                    unsigned wx=lerp_w[x];
                    uint32_t p=(a[c0]|((uint32_t)a[c0]<<16))&0x07E0F81Fu, q=(a[c1]|((uint32_t)a[c1]<<16))&0x07E0F81Fu;
                    uint32_t v=((p*(32-wx)+q*wx)>>5)&0x07E0F81Fu;
                    h[x-x0]=(uint16_t)(v|(v>>16));
                }
                hsrc[slot]=r;
            }
            const uint16_t *top=hrow[r0&1],*bot=hrow[r1&1];
            if(!wy || r0==r1) { memcpy(dst,top,w*sizeof(*dst)); continue; }
            for(int x=0;x<w;x++) {
                uint32_t p=(top[x]|((uint32_t)top[x]<<16))&0x07E0F81Fu, q=(bot[x]|((uint32_t)bot[x]<<16))&0x07E0F81Fu;
                uint32_t v=((p*(32-wy)+q*wy)>>5)&0x07E0F81Fu;
                dst[x]=(uint16_t)(v|(v>>16));
            }
        }
        orb_scale_us+=(unsigned)(esp_timer_get_time()-t0);
        return;
    }
''')
print('s3_18: Orbe layers counter-rotate, spike waves, voice halo, 25 fps drawing, bilinear enlargement')

# Double tap on Muse's face (the Orbe or the paired avatar) starts a conversation, as Muse's own
# call controls do (muse_call_start_touch). A single tap keeps its reaction (happy).
edit(ui, 'static void on_canvas_clicked(lv_event_t *e)\n{\n    (void)e;\n', """#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
static void orb_double_tap_release(lv_timer_t *t) { (void)t; muse_input_touch_talk(false); }
#endif
static void on_canvas_clicked(lv_event_t *e)
{
    (void)e;
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    {   /* s3_18.py: two taps within 400 ms = a tap of the talk key, which starts the Wi-Fi
           realtime call on this board (muse_voice.c: "starts at the press"). Press now, release
           120 ms later on an LVGL timer, as a finger would. */
        extern bool muse_voice_in_call(void);
        static int64_t s_tap_us;
        int64_t now = esp_timer_get_time();
        if (!s_volume_swipe.claimed && s_tap_us && now - s_tap_us < 400000) {
            s_tap_us = 0;
            if (!muse_voice_in_call() && !s_touch_talk_down) {
                ESP_LOGI(TAG, "touch: double tap, talk key tap (starts a conversation)");
                muse_input_touch_talk(true);
                lv_timer_t *t = lv_timer_create(orb_double_tap_release, 120, NULL);
                lv_timer_set_repeat_count(t, 1);
            }
            return;
        }
        s_tap_us = now;
    }
#endif
""")
print('s3_18: double tap on the face starts a conversation, bilinear rows cached per strip')

# Step A (19/12): 50..4000 neurons (pop.h, gov.h's orb_resize), >orb.n=N and a Neurones slider on
# the Display page. 100 keeps the trained cortex (orb_step). The screen shows 200 points: each one
# lights when any neuron cloned from it fires, so a large population folds onto the same Orbe.
edit(px, '        int64_t before=esp_timer_get_time();\n        orb_step(&brain,in.u);\n        snapshot(&out);\n', '''#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
        if(orb_n_want!=orb_n_now) orb_resize(&brain);   /* s3_18.py: step A */
#endif
        int64_t before=esp_timer_get_time();
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
        if(orb_pop.n) { orb_pop_step(&orb_pop,in.u); pop_snapshot(&out); } else
#endif
        { orb_step(&brain,in.u); snapshot(&out); }
''')
edit(px, '        if(seen && in.at-last_at>pdMS_TO_TICKS(500)) orb_gap(&brain);\n', '''        if(seen && in.at-last_at>pdMS_TO_TICKS(500)) orb_gap(&brain);
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
        if(seen && in.at-last_at>pdMS_TO_TICKS(500) && orb_pop.n) orb_pop_gap(&orb_pop);
#endif
''')
edit(px, '#ifdef ESP_PLATFORM\ntypedef struct { float u[4]; TickType_t at; } OrbInput;', '''#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
static void pop_snapshot(OrbView *out) {   /* s3_18.py: n neurons folded onto the 200 drawn points */
    const OrbPop *p=&orb_pop;
    memcpy(out->rates,p->net.rates,sizeof(out->rates));
    out->n=p->n<200?p->n:200;
    out->pulse=0;
    out->potential=0;
    memset(out->active,0,sizeof(out->active));
    memset(out->charge,0,sizeof(out->charge));
    for(unsigned i=0;i<p->n;i++) {
        const OrbCell *c=&p->cell[i];
        unsigned k=i%200;
        out->potential+=orb_clip(fabsf(c->v)/(1+c->a))/p->n;
        out->active[k]|=((p->fired[i>>3]>>(i&7))&1) || c->refractory;
        uint8_t q=(uint8_t)(255*orb_clip(c->v/(1+c->a)));
        if(q>out->charge[k]) out->charge[k]=q;
    }
}
#endif
#ifdef ESP_PLATFORM
typedef struct { float u[4]; TickType_t at; } OrbInput;''')
su = av.parent / 'muse_settings_ui.c'
edit(su, 'static void build_sleep_page(lv_obj_t *tile)\n', '''#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
/* s3_18.py: the Orbe's population, 50..4000 neurons (pop.h). */
unsigned orb_neurons(void);
void orb_set_neurons(unsigned n);
static const unsigned ORB_STEPS[] = {50, 75, 100, 150, 200, 300, 500, 750, 1000, 1500, 2000, 3000, 4000};
static lv_obj_t *s_orb_sl, *s_orb_val;
static void on_orb_neurons(lv_event_t *e)
{
    int v = lv_slider_get_value(s_orb_sl);
    set_val(s_orb_val, "%d", (int)ORB_STEPS[v]);
    if (lv_event_get_code(e) == LV_EVENT_RELEASED) orb_set_neurons(ORB_STEPS[v]);
}
static void orb_neurons_row(lv_obj_t *list)
{
    unsigned n = orb_neurons();
    int k = 0;
    for (int i = 0; i < (int)(sizeof ORB_STEPS / sizeof *ORB_STEPS); i++) if (ORB_STEPS[i] <= n) k = i;
    s_orb_sl = slider(list, "Neurones", 0, (int)(sizeof ORB_STEPS / sizeof *ORB_STEPS) - 1, k, &s_orb_val, on_orb_neurons);
    set_val(s_orb_val, "%d", (int)n);
}
#endif
static void build_sleep_page(lv_obj_t *tile)
''')
edit(su, '        text_size_row(list);\n', '''        text_size_row(list);
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
        orb_neurons_row(list);
#endif
''')
print('s3_18: step A, 50..4000 neurons (>orb.n=N, Display page slider), event-driven spikes, clones of the trained cortex')

# The Orbe as drawn by tagman45.github.io/Orbe (GENESIS, 19/12): 420 particles on a sphere around 20
# anchors with the page's colours, links between anchors with travelling sparks, spokes from the
# centre (inward while listening), a small 11-face shell turning the other way, a soft tinted core
# glow instead of the white disc, and the page's growth pulse: two rings from the centre, 2.4 s,
# strength log2(after/before), when the population grows (>orb.n, Neurones slider, 100->200 win).
sc.write_text(sc.read_text() + r"""
/* s3_18.py: the GENESIS page's elements (tagman45.github.io/Orbe) added on top of the Orbe's own scene. */
static float orb_t, orb_pulse_t0=-1, orb_pulse_k;
static const uint32_t web_rgb[20]={0x00e8ff,0x0060ff,0xffd000,0xff8800,0xff4040,0x00ffa0,0x00e8ff,0x80ff00,0xffd000,0xff8800,
                                   0xff4040,0x00ffa0,0x0060ff,0xd000ff,0xff00a0,0x00e8ff,0x0060ff,0x8000ff,0xffd000,0x00ff9d};
static const uint8_t web_edges[][2]={{0,1},{0,2},{0,13},{1,0},{1,2},{1,12},{2,0},{2,3},{2,4},{2,5},{2,8},{2,9},{2,10},{2,11},{2,12},{2,14},{2,17},{2,18},{2,19},{3,2},{3,5},{4,2},{4,8},{5,2},{5,3},{5,6},{5,7},{5,12},{6,8},{7,5},{8,4},{8,6},{9,11},{10,12},{11,9},{12,0},{12,1},{12,5},{12,10},{12,13},{12,14},{13,0},{13,1},{14,2},{15,16},{16,15},{17,2},{18,19},{19,18}};
static const float web_alpha[20]={.1f,.1f,.5f,.5f,.1f,.5f,.1f,.1f,.1f,.1f,.5f,.1f,.5f,.1f,.1f,.01f,.01f,.1f,.01f,.01f};
enum { WEB_N=420 };
static ORB_RAM float web_p[WEB_N][3];
static ORB_RAM uint8_t web_k[WEB_N];
static float web_anchor[20][3], web_act[20];
static int web_ready;
typedef struct { float x,y,z,s; } WebPoint;
static WebPoint web_proj(const float p[3],float m,float co,float si,float ct,float st,float R) {
    float x=p[0]*m,y=p[1]*m,z=p[2]*m;
    float u=x*co-z*si,v=x*si+z*co,yy=y*ct-v*st,zz=y*st+v*ct,s=3.8f/(3.8f+zz);
    return (WebPoint){96+u*R*s,94+yy*R*s,zz,s};
}
static void web_init(void) {
    const float phi=1.6180340f;
    const float ico[12][3]={{0,1,phi},{0,-1,phi},{0,1,-phi},{0,-1,-phi},{1,phi,0},{-1,phi,0},{1,-phi,0},{-1,-phi,0},
                            {phi,0,1},{phi,0,-1},{-phi,0,1},{-phi,0,-1}};
    for(int i=0;i<12;i++) for(int k=0;k<3;k++) web_anchor[i][k]=ico[i][k];
    int a=12;
    for(int x=-1;x<=1;x+=2) for(int y=-1;y<=1;y+=2) for(int z=-1;z<=1;z+=2) { web_anchor[a][0]=x; web_anchor[a][1]=y; web_anchor[a][2]=z; a++; }
    for(int i=0;i<20;i++) {
        float h=sqrtf(web_anchor[i][0]*web_anchor[i][0]+web_anchor[i][1]*web_anchor[i][1]+web_anchor[i][2]*web_anchor[i][2]);
        for(int k=0;k<3;k++) web_anchor[i][k]/=h;
    }
    for(int i=0;i<WEB_N;i++) {
        float y=1-2*(i+.5f)/WEB_N,an=i*2.399963f,r=sqrtf(1-y*y);
        web_p[i][0]=r*cosf(an); web_p[i][1]=y; web_p[i][2]=r*sinf(an);
        float best=-2; int k=0;
        for(int j=0;j<20;j++) {
            float d=web_anchor[j][0]*web_p[i][0]+web_anchor[j][1]*web_p[i][1]+web_anchor[j][2]*web_p[i][2];
            if(d>best) { best=d; k=j; }
        }
        web_k[i]=(uint8_t)k;
    }
    web_ready=1;
}
static inline float web_frac(float x) { return x-floorf(x); }
static void web_disc(int r,uint16_t c,unsigned peak) {   /* soft radial glow at the centre */
    int rr=r*r;
    for(int y=-r;y<=r;y++) for(int x=-r;x<=r;x++) {
        int d=rr-x*x-y*y;
        if(d>0) light_at(96+x,94+y,c,(unsigned)((unsigned long long)peak*d*d/((unsigned long long)rr*rr)));
    }
}
/* The growth pulse as a recruitment cloud (19/12, after the page's makeGrowthCloud/drawGrowth):
   somas with short dendrites fill a volume from the core, turn, twinkle and fade, in the Orbe's
   anchor colours. More dynamic than the page: faster turn, a flash at the core, sparks running out
   along the dendrites and a few synapses between neighbouring somas. An illustration of the
   growth, not a count or a synaptic map. */
typedef struct { float p[3], delay, size, phase; int16_t parent; uint8_t k; } WebGrow;
enum { GROW_MAX=64*8 };
static ORB_RAM WebGrow web_grow[GROW_MAX];
static unsigned web_grow_n, web_grow_seed=0x9e3779b9u;
static float web_rand(void) { web_grow_seed=web_grow_seed*1664525u+1013904223u; return web_grow_seed/4294967296.f; }
static void web_dir(float d[3]) { float z=2*web_rand()-1,a=6.2831853f*web_rand(),s=sqrtf(1-z*z); d[0]=s*cosf(a); d[1]=s*sinf(a); d[2]=z; }
static void web_grow_make(float strength) {
    web_grow_seed^=(uint32_t)(orb_t*1000)*2654435761u;
    unsigned somas=(unsigned)(24+40*strength); if(somas>64) somas=64;
    web_grow_n=0;
    for(unsigned i=0;i<somas;i++) {
        float d[3]; web_dir(d);
        float rad=.24f+.72f*cbrtf(web_rand()), delay=.04f+.24f*web_rand();
        int best=0; float bd=-2;   /* the colour of the nearest anchor, as the cloud's particles */
        for(int j=0;j<20;j++) { float x=d[0]*web_anchor[j][0]+d[1]*web_anchor[j][1]+d[2]*web_anchor[j][2]; if(x>bd){bd=x;best=j;} }
        int root=web_grow_n;
        web_grow[web_grow_n++]=(WebGrow){{d[0]*rad,d[1]*rad,d[2]*rad},delay,1.55f+1.15f*web_rand(),6.2831853f*web_rand(),-1,(uint8_t)best};
        int br=4+(int)(web_rand()*4);
        for(int j=0;j<br && web_grow_n<GROW_MAX;j++) {
            float o[3]; web_dir(o); float len=.035f+.17f*web_rand();
            WebGrow *r=&web_grow[root];
            web_grow[web_grow_n++]=(WebGrow){{r->p[0]+len*o[0],r->p[1]+len*o[1],r->p[2]+len*o[2]},
                delay+.045f+.08f*web_rand(),.5f+.8f*web_rand(),6.2831853f*web_rand(),(int16_t)root,(uint8_t)best};
        }
    }
}
static void web_pulse(float R,float co,float si,float ct,float st) {
    if(orb_pulse_t0<0) return;
    float u=(orb_t-orb_pulse_t0)/3.3f;
    if(u>=1 || u<0) { orb_pulse_t0=-1; return; }
    float limit=R*1.0f;
    float turn=u*1.7f, cs=cosf(turn), sn=sinf(turn);
    float appear=fminf(1,u/.2f), fade=fminf(1,(1-u)/.26f), env=appear*fade*(.72f+.28f*orb_pulse_k);
    float sp=fminf(1,u/.6f), spread=.18f+.82f*(1-powf(1-sp,2.6f));
    if(u<.18f) {   /* the flash at the core the cloud comes out of */
        float f=1-u/.18f;
        shine(96,94,(int)(10+30*u/.18f),0xffff,(unsigned)(160*f));
    }
    static ORB_RAM float px[GROW_MAX], py[GROW_MAX], pa[GROW_MAX], pz[GROW_MAX];
    for(unsigned i=0;i<web_grow_n;i++) {
        WebGrow *g=&web_grow[i];
        float a=g->p[0], b=g->p[1], z=g->p[2];
        float xx=a*cs-z*sn, zz=a*sn+z*cs, yy=b*ct-zz*st*.3f;   /* turn, with the Orbe's tilt */
        float depth=1/(1+zz*.23f);
        float life=fmaxf(0,fminf(1,(u-g->delay)/.18f));
        float local=.72f+.28f*life, drift=.03f*sinf(u*13+g->phase), tw=.65f+.35f*sinf(u*22+g->phase);
        px[i]=96+limit*depth*(xx*spread*local+drift);
        py[i]=94+limit*depth*(yy*spread*local+drift*.7f);
        pz[i]=depth;
        pa[i]=env*life*(.65f+.35f*depth)*tw;
    }
    for(unsigned i=0;i<web_grow_n;i++) {   /* dendrites, with a spark running out to the tip */
        WebGrow *g=&web_grow[i];
        if(g->parent<0 || pa[i]<=0) continue;
        int r=g->parent;
        uint16_t c=rgb565(web_rgb[g->k],1);
        OrbPoint A={px[r],py[r],0}, B={px[i],py[i],0};
        ray(A,B,c,(int)(255*fminf(.5f,fminf(pa[i],pa[r])*.45f)));
        float f=web_frac(u*2.6f+g->phase*.16f);
        light_at((int)(px[r]+(px[i]-px[r])*f),(int)(py[r]+(py[i]-py[r])*f),0xffff,(unsigned)(200*pa[i]));
    }
    unsigned prev=~0u;
    for(unsigned i=0;i<web_grow_n;i++) {   /* somas: halo + white core; dendrite tips: small dots */
        WebGrow *g=&web_grow[i];
        if(pa[i]<=0) { if(g->parent<0) prev=i; continue; }
        uint16_t c=rgb565(web_rgb[g->k],1);
        float sz=g->size*pz[i]*(.8f+.2f*spread)*1.4f;
        unsigned a=(unsigned)(255*fminf(1,pa[i]));
        if(g->parent<0) {
            shine((int)px[i],(int)py[i],(int)(sz*4.5f)+1,c,a*7/8);
            shine((int)px[i],(int)py[i],(int)sz+1,0xffff,a);
            if(prev!=~0u && pa[prev]>0 && ((i*7)&3)==0) {   /* a few synapses between somas */
                OrbPoint A={px[prev],py[prev],0}, B={px[i],py[i],0};
                ray(A,B,c,(int)(110*fminf(pa[i],pa[prev])));
            }
            prev=i;
        } else {
            shine((int)px[i],(int)py[i],(int)(sz*2.7f)+1,c,a/4);
            light_at((int)px[i],(int)py[i],c,a);
        }
    }
}
static void scene_web(float angle) {
    if(!web_ready) web_init();
    const float R=80;   /* fills the canvas inside Muse's blue ring (photo 19/12: 58 filled 60%) */
    uint16_t face_c[11];
    int dominant=0;
    for(int f=0;f<11;f++) { face_c[f]=rgb565(orb_rgb[f],1); if(view.rates[f]>view.rates[dominant]) dominant=f; }
    /* Activity of the 20 anchors: the neurons of each capacity (i%20), smoothed as on the page. */
    float target[20]={0}; unsigned cnt[20]={0};
    for(unsigned i=0;i<view.n;i++) { target[i%20]+=view.active[i]?1.f:view.charge[i]/400.f; cnt[i%20]++; }
    float energy=0;
    for(int k=0;k<20;k++) {
        float x=cnt[k]?target[k]/cnt[k]:0, tg=fminf(1,.08f+.9f*x);
        web_act[k]+=(tg-web_act[k])*.35f; energy+=web_act[k]/20;
    }
    float t=orb_t, co=cosf(orb_spin2), si=sinf(orb_spin2), tilt=.49f+.12f*sinf(t*.21f), ct=cosf(tilt), st=sinf(tilt);
    scene(angle);   /* the Orbe as it was: neurons, synapses, capacities, faces, waves, voice */
    WebPoint P[20];
    uint16_t col[20];
    for(int i=0;i<20;i++) {
        col[i]=rgb565(web_rgb[i],1);
        P[i]=web_proj(web_anchor[i],1+web_act[i]*.1f*sinf(t*2+i),co,si,ct,st,R);
    }
    for(unsigned k=0;k<sizeof web_edges/sizeof *web_edges;k++) {   /* links, sparks travelling along them */
        int i=web_edges[k][0], j=web_edges[k][1];
        float v=web_act[i], wave=.5f+.5f*sinf(t*3+k*.7f);
        OrbPoint a={P[i].x,P[i].y,0}, b={P[j].x,P[j].y,0};
        ray(a,b,col[i],(int)(255*(.045f+v*.32f*wave)*(.6f+web_alpha[i])));
        if(v>.17f) {
            float f=web_frac(t*.35f+k*.137f), x=a.x+(b.x-a.x)*f, y=a.y+(b.y-a.y)*f;
            shine((int)x,(int)y,2+(int)(v*3),col[i],(unsigned)(200*v));
            light_at((int)x,(int)y,0xffff,(unsigned)(180*v));
        }
    }
    for(int i=0;i<20;i++) {   /* spokes from the centre, inward while Muse listens */
        float a=web_act[i];
        OrbPoint c0={96,94,0}, p={P[i].x,P[i].y,0};
        ray(c0,p,col[i],(int)(255*(.03f+a*.18f)));
        if(a>.2f) {
            float f=web_frac(t*.4f+i*.13f);
            if(orb_inward) f=1-f;
            shine((int)(96+(p.x-96)*f),(int)(94+(p.y-94)*f),3,col[i],(unsigned)(200*a));
        }
    }
    for(int n=0;n<WEB_N;n++) {   /* the particle cloud (additive, no depth sort needed) */
        int k=web_k[n];
        float a=web_act[k], ph=n*3.71f, size=.8f+.4f*(.5f+.5f*sinf(n*9.71f));
        float wave=sinf(t*3+ph), breath=sinf(t*1.6f+web_p[n][1]*6);
        WebPoint q=web_proj(web_p[n],1+1.3f*(.025f+a*.12f)*wave+energy*.035f*breath,co,si,ct,st,R);
        float f=powf(.5f+.5f*sinf(t*3.7f+ph),4);
        float r=(1.15f+size*.6f+a*1.1f+f*(.65f+a*2.4f))*q.s*.42f;
        int gr=(int)(r*3.2f+.5f); if(gr<2) gr=2;
        shine((int)q.x,(int)q.y,gr,col[k],(unsigned)(255*(.16f+a*.22f+f*.42f)*.8f));
        light_at((int)q.x,(int)q.y,col[k],(unsigned)(255*(.42f+a*.35f+f*.23f)));
        if(f>.75f) light_at((int)q.x,(int)q.y,0xffff,(unsigned)(200*f));
    }
    for(int i=0;i<20;i++) {   /* the anchors; hubs 2,5,12,13,19 glow wider */
        float a=web_act[i], f=.5f+.5f*sinf(t*3+i);
        float r=(3+a*4+f*2*a)*P[i].s*.42f;
        int hub=i==2||i==5||i==12||i==13||i==19;
        shine((int)P[i].x,(int)P[i].y,(int)(r*(hub?4.4f:3.2f))+2,col[i],(unsigned)(255*(.35f+a*.6f)*.55f));
        shine((int)P[i].x,(int)P[i].y,(int)r+1,col[i],230);
        light_at((int)P[i].x,(int)P[i].y,0xffff,(unsigned)(255*(.3f+f*a*.65f)));
    }
    if(view.pulse==8 && orb_pulse_t0<0) orb_grow_req=1;   /* 100 -> 200: log2(2) = 1 */
    if(orb_grow_req>0) { orb_pulse_k=fminf(1,orb_grow_req); orb_grow_req=0; orb_pulse_t0=t; web_grow_make(orb_pulse_k); }
    web_pulse(R,co,si,ct,st);
}
""")
edit(px, '    int64_t t0=esp_timer_get_time();\n    scene(angle);\n', '    int64_t t0=esp_timer_get_time();\n    orb_t=pose->t;\n    scene_web(angle);   /* s3_18.py: the GENESIS look */\n')
print('s3_18: GENESIS look (tagman45.github.io/Orbe): 420 particles, 20 anchors, sparks, spokes, growth pulse as a recruitment cloud (somas, dendrites, synapses)')

edit(sc, '            light_at(96+x,94+y,0xffff,a/3);\n', '            light_at(96+x,94+y,0xffff,a/10);   /* s3_18.py: tinted glow, not a white disc */\n')
edit(sc, '    if(view.pulse) {\n        int radius=92-6*view.pulse;', '    if(0 && view.pulse) {   /* s3_18.py: the growth pulse is drawn as clusters (web_pulse) */\n        int radius=92-6*view.pulse;')
# Muse at 352 px on the 368 px wide screen (home layout gave 320).
edit(ui, '        s_canvas_px = s_hg.muse_px;\n', '''        s_canvas_px = s_hg.muse_px;
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
        if (s_w >= 360) s_canvas_px = 352;   /* s3_18.py: a larger Orbe, the screen has room */
#endif
''')
print('s3_18: GENESIS elements added on top of the Orbe (not replacing it), Muse canvas 352 px')

# 19/12 (photo): the single rings go, every wave is a cloud of particles flying out to the screen's
# edges; Orbe centred on Muse's ring; sharper, cheaper glows; per-part draw costs in the log.
_t = sc.read_text()
_t = _t.replace("""    for(int k=0;k<4;k++) if(orb_wave[k]>0) {
        int r=(int)orb_wave[k];
        unsigned a=(unsigned)(170*(1-orb_wave[k]/97.f));
        ring(r-1,color[dominant],a/2); ring(r,color[dominant],a); ring(r+1,color[dominant],a/2);
        ring(r,0xffff,a/3);
    }""", """    { int64_t tb=esp_timer_get_time(); orb_burst(color); orb_sec_us[5]+=(uint32_t)(esp_timer_get_time()-tb); }   /* s3_18.py 19/12: each spike wave is a particle cloud flying outward */""", 1)
_t = _t.replace("""        for(int k=-3;k<=3;k++) ring(r+k,color[dominant],a*(4-(k<0?-k:k))/4);
        ring(r,0xffff,a/2);""", """        orb_corona(r,color[dominant],a);   /* s3_18.py 19/12: sparkles, not a ring */""", 1)
_t = _t.replace("    if((unsigned)x>=192 || (unsigned)y>=183 || !alpha) return;",
                "    if((unsigned)x>=192 || (unsigned)y>=192 || !alpha) return;   /* s3_18.py: all rows (home layout, no meter) */", 1)
for _k in ("orb_burst(color)", "orb_corona(r", "y>=192 ||"):
    assert _k in _t, _k
sc.write_text(_t)

# The helpers, before scene(): fast glow (weight tables, no division per pixel), burst, corona.
edit(sc, 'static void scene(float angle) {\n    float co2=', r"""static uint32_t orb_sec_us[6];   /* s3_18.py: draw cost per part, us per 10 s: scene, cloud, links, anchors, pulse, bursts */
static uint8_t glow_w[13][25*25];   /* weight 255*(d/rr)^2 for radius 1..12, internal RAM */
static void glow(int x,int y,int r,uint16_t c,unsigned a) {   /* shine() without a division per pixel */
    if(r<1) r=1;
    if(r>12) r=12;
    uint8_t *w=glow_w[r];
    if(!w[r*(2*r+1)+r]) {
        int rr=r*r;
        for(int j=-r;j<=r;j++) for(int i=-r;i<=r;i++) { int d=rr-i*i-j*j; w[(j+r)*(2*r+1)+i+r]=d>0?(uint8_t)(255*d*d/(rr*rr)):0; }
    }
    if(x+r<0 || y+r<0 || x-r>=192 || y-r>=192) return;
    for(int j=-r;j<=r;j++) { const uint8_t *row=w+(j+r)*(2*r+1)+r; for(int i=-r;i<=r;i++) if(row[i]) light_at(x+i,y+j,c,a*row[i]>>8); }
}
static inline uint32_t orb_hash(uint32_t h) { h*=2654435761u; h^=h>>15; h*=2246822519u; h^=h>>13; return h; }
static unsigned orb_wave_id[4], orb_wave_next=1;
static void orb_burst(const uint16_t *color) {
    /* 72 particles per wave, each on its own 3D direction and speed: a cloud that spreads from the
       core and grazes the screen's edges (radius up to ~100 of 96), fading as it goes. */
    for(int k=0;k<4;k++) if(orb_wave[k]>0) {
        if(!orb_wave_id[k]) orb_wave_id[k]=orb_wave_next++;
        float w=orb_wave[k]/96.f, fade=1-w*w*.85f;
        for(int i=0;i<72;i++) {
            uint32_t h=orb_hash(orb_wave_id[k]*131u+i);
            float z=((h&1023)/511.5f-1), an=((h>>10)&1023)*.0061359f, sq=sqrtf(fmaxf(0,1-z*z));
            float sp=.55f+.5f*((h>>20)&255)/255.f, r=orb_wave[k]*sp*1.04f;
            float s=3.8f/(3.8f+z*.8f);
            int x=96+(int)(cosf(an)*sq*r*s), y=94+(int)(sinf(an)*sq*r*s);
            unsigned a=(unsigned)(230*fade*(.55f+.45f*s));
            uint16_t c=color[(h>>28)%11];
            glow(x,y,1+(int)(1.6f*s),c,a/2);
            light_at(x,y,0xffff,a*3/4);
        }
    } else orb_wave_id[k]=0;
}
static void orb_corona(int r,uint16_t c,unsigned a) {   /* the voice: twinkling sparkles around the rim */
    for(int i=0;i<56;i++) {
        uint32_t h=orb_hash(i*977u+(uint32_t)(orb_voice*40));
        float an=i*.1121997f+orb_spin2*.5f, rr=r+(int)(h&15)-7;
        int x=96+(int)(cosf(an)*rr), y=94+(int)(sinf(an)*rr);
        glow(x,y,2,c,a/2);
        light_at(x,y,0xffff,a/2);
    }
}
static void scene(float angle) {
    float co2=""")

# The page's particle cloud: sharper (smaller glow), table glow, limited swell; timers per part.
_t = sc.read_text()
_rep = [
 ("""        int gr=(int)(r*3.2f+.5f); if(gr<2) gr=2;
        shine((int)q.x,(int)q.y,gr,col[k],(unsigned)(255*(.16f+a*.22f+f*.42f)*.8f));""",
  """        int gr=(int)(r*2.3f+.5f); if(gr<1) gr=1;   /* 19/12: sharper, half the pixels */
        glow((int)q.x,(int)q.y,gr,col[k],(unsigned)(255*(.16f+a*.22f+f*.42f)*.8f));"""),
 ("WebPoint q=web_proj(web_p[n],1+1.3f*(.025f+a*.12f)*wave+energy*.035f*breath,co,si,ct,st,R);",
  "WebPoint q=web_proj(web_p[n],fminf(1.08f,1+1.3f*(.025f+a*.12f)*wave+energy*.035f*breath),co,si,ct,st,R);"),
 ("    scene(angle);   /* the Orbe as it was", "    int64_t tq=esp_timer_get_time(), tn;\n    scene(angle);   /* the Orbe as it was"),
 ("    WebPoint P[20];\n    uint16_t col[20];", "    tn=esp_timer_get_time(); orb_sec_us[0]+=(uint32_t)(tn-tq); tq=tn;\n    WebPoint P[20];\n    uint16_t col[20];"),
 ("    for(int n=0;n<WEB_N;n++) {   /* the particle cloud", "    tn=esp_timer_get_time(); orb_sec_us[2]+=(uint32_t)(tn-tq); tq=tn;\n    for(int n=0;n<WEB_N;n++) {   /* the particle cloud"),
 ("    for(int i=0;i<20;i++) {   /* the anchors;", "    tn=esp_timer_get_time(); orb_sec_us[1]+=(uint32_t)(tn-tq); tq=tn;\n    for(int i=0;i<20;i++) {   /* the anchors;"),
 ("    if(view.pulse==8 && orb_pulse_t0<0) orb_grow_req=1;", """    tn=esp_timer_get_time(); orb_sec_us[3]+=(uint32_t)(tn-tq); tq=tn;
    if(view.pulse==8 && orb_pulse_t0<0) orb_grow_req=1;
    { static float last=-100, ema; unsigned fired=0;   /* 19/12: a pulse when spikes burst, at most every 7 s */
      for(unsigned i=0;i<view.n;i++) fired+=view.active[i]!=0;
      ema+=(fired-ema)*.05f;
      if(orb_pulse_t0<0 && t-last>7 && fired>ema*1.8f+3) { orb_grow_req=.45f; last=t; }
      if(orb_pulse_t0>=0) last=t; }"""),
 ("    web_pulse(R,co,si,ct,st);\n}", "    web_pulse(R,co,si,ct,st);\n    orb_sec_us[4]+=(uint32_t)(esp_timer_get_time()-tq);\n}"),
 ("    float limit=R*1.0f;", "    float limit=R*1.22f;   /* 19/12: out to the screen edges */"),
 ("""        float d[3]; web_dir(d);
        float rad=.24f+.72f*cbrtf(web_rand()), delay=.04f+.24f*web_rand();""",
  """        float d[3]; web_dir(d);
        if(web_rand()<.6f) {   /* most somas grow where activity converges: the busiest anchors */
            int a=0; float best=-1;
            for(int j=0;j<20;j++) { float v=web_act[j]*(.6f+.4f*web_rand()); if(v>best){best=v;a=j;} }
            for(int k=0;k<3;k++) d[k]=web_anchor[a][k]+.45f*d[k];
            float m=sqrtf(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
            for(int k=0;k<3;k++) d[k]/=m;
        }
        float rad=.24f+.72f*cbrtf(web_rand()), delay=.04f+.24f*web_rand();"""),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, _a[:60]
    _t = _t.replace(_a, _b)
sc.write_text(_t)

# The parts in the draw log, then reset.
edit(px, 'orb_scale_us/10,orb_budget_ok?" smooth":" plain");', '''orb_scale_us/10,orb_budget_ok?" smooth":" plain");
        if(report_at && frames) { ESP_LOGI("spykorbe","draw parts us/frame: scene=%u cloud=%u links=%u anchors=%u pulse=%u bursts=%u (bursts inside scene)",
                               (unsigned)(orb_sec_us[0]/frames),(unsigned)(orb_sec_us[1]/frames),(unsigned)(orb_sec_us[2]/frames),
                               (unsigned)(orb_sec_us[3]/frames),(unsigned)(orb_sec_us[4]/frames),(unsigned)(orb_sec_us[5]/frames));
                               memset(orb_sec_us,0,sizeof orb_sec_us); }''')

# Centre: the scene's centre (grid 96,94) on the centre of Muse's ring (the screen's).
edit(ui, '        s_big_y = s_hg.muse_y;\n', '''        s_big_y = s_hg.muse_y;
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
        s_big_y = s_canvas_px / 2 - 94 * s_canvas_px / 192;   /* s3_18.py: the Orbe's centre on the ring's */
#endif
''')
print('s3_18: waves as outward particle clouds to the edges, no rings; centred on the ring; sharper glows; activity pulse; draw parts logged')

# 19/12 b. Measured on the board (cap-burst): per frame scene 14.4 ms, particle cloud 20.2 ms, links 3.1,
# anchors 1.0, enlargement ~19 ms, all one after the other on Muse's UI thread (~12 fps).
# This board takes Muse's full layout (log "UI up: 368x448, 320 px Muse"), not the home one: the
# 352 px size and the centring go there. Crisp centres: the scene lists each particle's centre and the
# bilinear scaler stamps them at screen resolution, so they stay sharp after the x1.83 enlargement.
# The cloud: maths in one pass (phasors, no sinf/powf per particle), glows in row order. One world
# model: forecast.h's three channels are a subset of wm's (gov.h), it stops on this board.

# ---- Layout: Muse's full layout on this board.
edit(ui, '    s_dy = (s_h - 466) / 2;\n', '''#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    if (!s_small && s_w >= 360) s_canvas_px = 352;   /* s3_18.py 19/12: full layout here (it gave 320): the Orbe gets 352 */
#endif
    s_dy = (s_h - 466) / 2;
''')
edit(ui, '    s_big_y = s_small ? 0 : art_bottom - (s_canvas_px / 2 - ART_BLANK_ROWS * (s_canvas_px / MUSE_PX_W));\n',
     '''    s_big_y = s_small ? 0 : art_bottom - (s_canvas_px / 2 - ART_BLANK_ROWS * (s_canvas_px / MUSE_PX_W));
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    if (!s_small) s_big_y = s_canvas_px / 2 - 94 * s_canvas_px / 192;   /* s3_18.py 19/12: the Orbe's centre on the ring's (the screen's) */
#endif
''')

# ---- Pixel count (cost per pixel) in light_at.
edit(sc, '    if((unsigned)x>=192 || (unsigned)y>=192 || !alpha) return;   /* s3_18.py: all rows (home layout, no meter) */\n',
     '    if((unsigned)x>=192 || (unsigned)y>=192 || !alpha) return;   /* s3_18.py: all rows (home layout, no meter) */\n    orb_px_n++;\n')
edit(sc, 'static inline void light_at(int x,int y,uint16_t c,unsigned alpha) {\n',
     'static uint32_t orb_px_n;   /* s3_18.py: grid pixels blended, for the cost log */\nstatic inline void light_at(int x,int y,uint16_t c,unsigned alpha) {\n')

# ---- Crisp centres, listed by the scene, stamped by the scaler.
edit(sc, 'static uint32_t orb_sec_us[6];', r"""/* s3_18.py 19/12: crisp centres. The scene lists each particle's centre (core_add); the bilinear
   scaler stamps them at screen resolution after the enlargement (core_row). Two lists: the scaler
   reads the one published last. Without the smooth scaler (lean), core_add draws into the grid. */
typedef struct { int16_t x, y; uint16_t c; uint8_t a, r; } OrbCore;
enum { CORE_MAX=1536, CORE_BANDS=64 };
static ORB_RAM OrbCore core_tmp[CORE_MAX], core_buf[3][CORE_MAX];   /* one list per frame grid */
static uint16_t core_band[3][CORE_BANDS+1];
static unsigned core_tmp_n, core_drop, core_sum, orb_px_cloud;
static volatile int core_front=-1;   /* the list of the frame on screen (-1: none) */
static volatile int orb_gd=1;        /* the frame grid being drawn (muse_pixel.c) */
static int core_on;
static void core_add(float gx,float gy,uint16_t c,unsigned a,int r) {
    if(!a) return;
    if(!core_on) { light_at((int)gx,(int)gy,c,a); return; }
    if(core_tmp_n>=CORE_MAX) { core_drop++; return; }
    int px=mapped_px>0 ? mapped_px : 352;
    int x=(int)(gx*px*(1.f/192)+.5f), y=(int)(gy*px*(1.f/192)+.5f);
    if(x<-2 || y<-2 || x>=px+2 || y>=px+2) return;
    if(r<0) r=0;
    if(r>2) r=2;
    core_tmp[core_tmp_n++]=(OrbCore){(int16_t)x,(int16_t)y,c,(uint8_t)(a>255 ? 255 : a),(uint8_t)r};
}
static void core_publish(int b) {   /* counting sort by 8-row band of the top row, into frame b's list */
    static unsigned cnt[CORE_BANDS], pos[CORE_BANDS];
    uint16_t *band=core_band[b];
    memset(cnt,0,sizeof cnt);
    for(unsigned i=0;i<core_tmp_n;i++) { int top=core_tmp[i].y-core_tmp[i].r, k=top<0 ? 0 : top>>3; cnt[k<CORE_BANDS ? k : CORE_BANDS-1]++; }
    band[0]=0;
    for(int k=0;k<CORE_BANDS;k++) { band[k+1]=band[k]+cnt[k]; pos[k]=band[k]; }
    for(unsigned i=0;i<core_tmp_n;i++) {
        int top=core_tmp[i].y-core_tmp[i].r, k=top<0 ? 0 : top>>3;
        if(k>=CORE_BANDS) k=CORE_BANDS-1;
        core_buf[b][pos[k]++]=core_tmp[i];
    }
    core_sum+=core_tmp_n;
    core_tmp_n=0;
}
static const uint8_t core_k[3][5][5]={   /* a small disc with soft edges: one pixel, 3x3, 5x5 */
    {{0,0,0,0,0},{0,0,0,0,0},{0,0,255,0,0},{0,0,0,0,0},{0,0,0,0,0}},
    {{0,0,0,0,0},{0,60,150,60,0},{0,150,255,150,0},{0,60,150,60,0},{0,0,0,0,0}},
    {{0,40,90,40,0},{40,170,230,170,40},{90,230,255,230,90},{40,170,230,170,40},{0,40,90,40,0}}};
static void core_row(uint16_t *dst,int y,int x0,int x1,int f) {   /* additive, saturating, one screen row */
    const OrbCore *cb=core_buf[f];
    const uint16_t *band=core_band[f];
    for(int bb=(y>>3)-1;bb<=(y>>3);bb++) {
        if(bb<0 || bb>=CORE_BANDS) continue;
        for(unsigned i=band[bb];i<band[bb+1];i++) {
            const OrbCore *q=&cb[i];
            int r=q->r, dy=y-q->y;
            if(dy<-r || dy>r) continue;
            const uint8_t *k=core_k[r][dy+2];
            unsigned cr=q->c>>11, cg=(q->c>>5)&63, cl=q->c&31;
            for(int dx=-r;dx<=r;dx++) {
                int x=q->x+dx;
                if(x<x0 || x>x1) continue;
                unsigned w=k[dx+2]*q->a;
                if(!w) continue;
                uint16_t *p=&dst[x-x0], o=*p;
                unsigned rr=(o>>11)+((cr*w)>>16), gg=((o>>5)&63)+((cg*w)>>16), bl=(o&31)+((cl*w)>>16);
                *p=(uint16_t)(((rr>31 ? 31 : rr)<<11)|((gg>63 ? 63 : gg)<<5)|(bl>31 ? 31 : bl));
            }
        }
    }
}
static uint32_t orb_sec_us[8];""")
_t = sc.read_text()
_t = _t.replace('static uint32_t orb_sec_us[8]; ', 'static uint32_t orb_sec_us[8];   /* 6: cloud maths, 7: unused */ ', 1)
# Bursts, corona, links, anchors, pulse: their white centres become crisp centres.
_rep = [
 ("            light_at(x,y,0xffff,a*3/4);\n", "            core_add((float)x,(float)y,0xffff,a*3/4,s>1.05f ? 1 : 0);\n"),
 ("        light_at(x,y,0xffff,a/2);\n", "        core_add((float)x,(float)y,0xffff,a/2,0);\n"),
 ("            light_at((int)x,(int)y,0xffff,(unsigned)(180*v));\n", "            core_add(x,y,0xffff,(unsigned)(180*v),1);\n"),
 ("        light_at((int)P[i].x,(int)P[i].y,0xffff,(unsigned)(255*(.3f+f*a*.65f)));\n",
  "        core_add(P[i].x,P[i].y,0xffff,(unsigned)(255*(.3f+f*a*.65f)),hub ? 2 : 1);\n"),
 ("            shine((int)px[i],(int)py[i],(int)sz+1,0xffff,a);\n",
  "            shine((int)px[i],(int)py[i],(int)sz,0xffff,a/2);\n            core_add(px[i],py[i],0xffff,a,sz>1.6f ? 2 : 1);\n"),
 ("            light_at((int)px[i],(int)py[i],c,a);\n", "            core_add(px[i],py[i],c,a,0);\n"),
 ("        light_at((int)(px[r]+(px[i]-px[r])*f),(int)(py[r]+(py[i]-py[r])*f),0xffff,(unsigned)(200*pa[i]));\n",
  "        core_add(px[r]+(px[i]-px[r])*f,py[r]+(py[i]-py[r])*f,0xffff,(unsigned)(200*pa[i]),0);\n"),
 # One pass over the neurons: anchors' activity and the pulse detector's count.
 ("    float target[20]={0}; unsigned cnt[20]={0};\n    for(unsigned i=0;i<view.n;i++) { target[i%20]+=view.active[i]?1.f:view.charge[i]/400.f; cnt[i%20]++; }\n",
  "    float target[20]={0}; unsigned cnt[20]={0}, fired=0;\n    for(unsigned i=0;i<view.n;i++) { target[i%20]+=view.active[i]?1.f:view.charge[i]/400.f; cnt[i%20]++; fired+=view.active[i]!=0; }   /* 19/12: one pass */\n"),
 ("    { static float last=-100, ema; unsigned fired=0;   /* 19/12: a pulse when spikes burst, at most every 7 s */\n      for(unsigned i=0;i<view.n;i++) fired+=view.active[i]!=0;\n",
  "    { static float last=-100, ema;   /* 19/12: a pulse when spikes burst, at most every 7 s (fired: counted above) */\n"),
 # Constants of each particle, once.
 ("static ORB_RAM uint8_t web_k[WEB_N];\n", "static ORB_RAM uint8_t web_k[WEB_N];\nstatic ORB_RAM float web_c[WEB_N][4], web_size[WEB_N];   /* cos, sin of the phase and of 6y; size */\n"),
 ("        web_k[i]=(uint8_t)k;\n    }\n    web_ready=1;\n",
  "        web_k[i]=(uint8_t)k;\n        float ph=i*3.71f;\n        web_c[i][0]=cosf(ph); web_c[i][1]=sinf(ph); web_c[i][2]=cosf(web_p[i][1]*6); web_c[i][3]=sinf(web_p[i][1]*6);\n        web_size[i]=.8f+.4f*(.5f+.5f*sinf(i*9.71f));\n    }\n    web_ready=1;\n"),
 # Publish the centres at the end of the frame.
 ("    web_pulse(R,co,si,ct,st);\n    orb_sec_us[4]+=(uint32_t)(esp_timer_get_time()-tq);\n}",
  "    web_pulse(R,co,si,ct,st);\n    orb_sec_us[4]+=(uint32_t)(esp_timer_get_time()-tq);\n    core_publish(orb_gd);\n}"),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, (_t.count(_a), _a[:70])
    _t = _t.replace(_a, _b)
# The cloud, rewritten: pass 1 maths with phasors, insertion sort by row, pass 2 glows + crisp centres.
_s = _t.index("    for(int n=0;n<WEB_N;n++) {   /* the particle cloud")
_e = _t.index("        if(f>.75f) light_at((int)q.x,(int)q.y,0xffff,(unsigned)(200*f));\n    }\n", _s)
_e += len("        if(f>.75f) light_at((int)q.x,(int)q.y,0xffff,(unsigned)(200*f));\n    }\n")
_t = _t[:_s] + r"""    {   /* the particle cloud (19/12): maths in one pass, then glows in row order (PSRAM cache) */
        static ORB_RAM float cx[WEB_N], cy[WEB_N], cz[WEB_N], cf[WEB_N];
        static uint16_t order[WEB_N];
        static int order_ready;
        if(!order_ready) { for(int n=0;n<WEB_N;n++) order[n]=(uint16_t)n; order_ready=1; }
        float s3=sinf(t*3), c3=cosf(t*3), s37=sinf(t*3.7f), c37=cosf(t*3.7f), s16=sinf(t*1.6f), c16=cosf(t*1.6f);
        for(int n=0;n<WEB_N;n++) {
            float a=web_act[web_k[n]];
            float wave=s3*web_c[n][0]+c3*web_c[n][1], breath=s16*web_c[n][2]+c16*web_c[n][3];
            WebPoint q=web_proj(web_p[n],fminf(1.08f,1+1.3f*(.025f+a*.12f)*wave+energy*.035f*breath),co,si,ct,st,R);
            float h=.5f+.5f*(s37*web_c[n][0]+c37*web_c[n][1]);
            h*=h;
            cx[n]=q.x; cy[n]=q.y; cz[n]=q.s; cf[n]=h*h;
        }
        for(int i=1;i<WEB_N;i++) {   /* nearly sorted from the last frame */
            uint16_t v=order[i];
            float y=cy[v];
            int j=i-1;
            while(j>=0 && cy[order[j]]>y) { order[j+1]=order[j]; j--; }
            order[j+1]=v;
        }
        int64_t tm=esp_timer_get_time(); orb_sec_us[6]+=(uint32_t)(tm-tq);
        uint32_t px0=orb_px_n;
        for(int i=0;i<WEB_N;i++) {
            int n=order[i], k=web_k[n];
            float a=web_act[k], f=cf[n], s=cz[n];
            float r=(1.15f+web_size[n]*.6f+a*1.1f+f*(.65f+a*2.4f))*s*.42f;
            int gr=(int)(r*2.3f+.5f);
            if(gr<1) gr=1;
            glow((int)cx[n],(int)cy[n],gr,col[k],(unsigned)(255*(.16f+a*.22f+f*.42f)*.8f));
            core_add(cx[n],cy[n],col[k],(unsigned)(255*(.42f+a*.35f+f*.23f)),s>1.05f || f>.5f ? 2 : s>.9f ? 1 : 0);
            if(f>.75f) core_add(cx[n],cy[n],0xffff,(unsigned)(200*f),s>1.05f ? 1 : 0);
        }
        orb_px_cloud+=orb_px_n-px0;
    }
""" + _t[_e:]
sc.write_text(_t)

# ---- The scaler stamps the crisp centres after each enlarged row; the frame turns them on.
_p = px.read_text()
_rep = [
 ("        int hsrc[2]={-1,-1}, w=x1-x0+1;\n", "        int hsrc[2]={-1,-1}, w=x1-x0+1, cf=core_front;   /* s3_18.py 19/12: crisp centres list */\n"),
 ("            if(!wy || r0==r1) { memcpy(dst,top,w*sizeof(*dst)); continue; }\n",
  "            if(!wy || r0==r1) { memcpy(dst,top,w*sizeof(*dst)); if(cf>=0) core_row(dst,y,x0,x1,cf); continue; }\n"),
 ("                dst[x]=(uint16_t)(v|(v>>16));\n            }\n        }\n        orb_scale_us+=",
  "                dst[x]=(uint16_t)(v|(v>>16));\n            }\n            if(cf>=0) core_row(dst,y,x0,x1,cf);\n        }\n        orb_scale_us+="),
 ("    orb_t=pose->t;\n    scene_web(angle);", "    orb_t=pose->t;\n    core_on=orb_budget_ok && mapped_px>=192;   /* s3_18.py 19/12: crisp centres only with the smooth scaler */\n    scene_web(angle);"),
 # The cost log: parts, cloud maths, pixels per frame, centres per frame.
 ('''        if(report_at && frames) { ESP_LOGI("spykorbe","draw parts us/frame: scene=%u cloud=%u links=%u anchors=%u pulse=%u bursts=%u (bursts inside scene)",
                               (unsigned)(orb_sec_us[0]/frames),(unsigned)(orb_sec_us[1]/frames),(unsigned)(orb_sec_us[2]/frames),
                               (unsigned)(orb_sec_us[3]/frames),(unsigned)(orb_sec_us[4]/frames),(unsigned)(orb_sec_us[5]/frames));
                               memset(orb_sec_us,0,sizeof orb_sec_us); }''',
  '''        if(report_at && frames) { unsigned pf=orb_rframes?orb_rframes:frames;   /* 19/12 j: parts are summed over drawn frames */
                               ESP_LOGI("spykorbe","draw parts us/frame: scene=%u cloud=%u (maths %u) links=%u anchors=%u pulse=%u bursts=%u; px/frame=%u (cloud %u) centres/frame=%u dropped=%u",
                               (unsigned)(orb_sec_us[0]/pf),(unsigned)(orb_sec_us[1]/pf),(unsigned)(orb_sec_us[6]/pf),(unsigned)(orb_sec_us[2]/pf),
                               (unsigned)(orb_sec_us[3]/pf),(unsigned)(orb_sec_us[4]/pf),(unsigned)(orb_sec_us[5]/pf),
                               (unsigned)(orb_px_n/pf),orb_px_cloud/pf,core_sum/pf,core_drop);
                               memset(orb_sec_us,0,sizeof orb_sec_us); orb_px_n=orb_px_cloud=core_sum=core_drop=0; }'''),
 # One world model: forecast.h's channels (step cost, internal, PSRAM) are wm's 0, 1 and 3.
 ("        observe_device(in.u,out.rates,us);\n",
  "#ifndef CONFIG_MUSE_BOARD_WAVESHARE_S3_18   /* s3_18.py 19/12: one world model here, wm (gov.h) */\n        observe_device(in.u,out.rates,us);\n#endif\n"),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, (_p.count(_a), _a[:70])
    _p = _p.replace(_a, _b)
px.write_text(_p)
print('s3_18: 352 px and centred in the full layout; crisp centres at screen resolution; cloud maths in one pass, row order; one world model; px/centres in the cost log')

# 19/12 c. 24 images per second. Measured (cap-burst): scene ~39 ms + enlargement ~19 ms, one after the other
# on Muse's UI thread (~58 ms, ~12 fps) while the other core runs the neurons (~2 ms a step). Now a render
# task ("orbr", PSRAM stack) draws the scene at up to 25 fps into one of three grids; Muse's UI shows the
# last finished one (taken between two refreshes, never during one, so no strip mixes two frames). With
# three grids a frame that ends a little after a tick costs that frame only, not every other tick.
# Neuron time is unchanged (the worker and submit() as before). The cloud is a real recruitment: the burst
# detector asks gov.h for neurons (orb_boost); the pulse plays when the worker has really grown the
# population, with as many somas as the page's formula gives for the neurons added.

_p = px.read_text()
_rep = [
 ("static ORB_RAM uint16_t grid[192*192];\n",
  "static ORB_RAM uint16_t grid_mem[3][192*192];   /* s3_18.py 19/12: on screen, ready, being drawn */\n"
  "static uint16_t *grid=grid_mem[1];                 /* the one being drawn */\n"
  "static uint16_t *volatile orb_front=grid_mem[0];  /* the one on screen (scaler, cells) */\n"),
 ("    return (unsigned)x<64 && (unsigned)y<64 ? grid[(3*y)*192+3*x] : 0;\n",
  "    return (unsigned)x<64 && (unsigned)y<64 ? orb_front[(3*y)*192+3*x] : 0;\n"),
 ("void muse_pixel_scale(uint16_t *dst,int stride_px,int x0,int x1,int y0,int y1) {\n",
  "void muse_pixel_scale(uint16_t *dst,int stride_px,int x0,int x1,int y0,int y1) {\n"
  "    const uint16_t *grid=(const uint16_t *)orb_front;   /* s3_18.py 19/12: the last finished frame */\n"),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, (_p.count(_a), _a[:70])
    _p = _p.replace(_a, _b)

_a = "void muse_pixel_render(const muse_pose_t *pose) {\n"
assert _p.count(_a) == 1
_p = _p.replace(_a, r"""/* s3_18.py 19/12: the render task and three frame grids: orb_gf on screen, orb_gr finished and not yet
   shown (-1: none), orb_gd being drawn. The UI takes orb_gr; the task draws into the one left free. */
static volatile int orb_gf=0, orb_gr=-1, orb_ractive, orb_rbusy, orb_rfail;
static volatile int64_t orb_rkick_us;   /* the UI's last frame request: the task stops 200 ms after */
static float orb_rangle;
static uint32_t orb_rcost_sum, orb_rcost_max, orb_rframes;
static portMUX_TYPE orb_rmux=portMUX_INITIALIZER_UNLOCKED;
static void orb_fill(uint16_t *g) {
    uint32_t v=bg|((uint32_t)bg<<16), *p=(uint32_t *)g;
    for(int i=0;i<192*192/2;i++) p[i]=v;
}
static void orb_draw_frame(void) {   /* one frame into orb_gd, then it becomes the ready one */
    int64_t t0=esp_timer_get_time();
    grid=grid_mem[orb_gd];
    orb_fill(grid);
    scene_web(orb_rangle);   /* lists its crisp centres in orb_gd's list */
    unsigned cost=(unsigned)(esp_timer_get_time()-t0);
    orb_rcost_sum+=cost; if(cost>orb_rcost_max) orb_rcost_max=cost; orb_rframes++;
    taskENTER_CRITICAL(&orb_rmux);
    int old=orb_gr;
    orb_gr=orb_gd;
    orb_gd=old>=0 ? old : 3-orb_gf-orb_gr;   /* a skipped frame's grid, or the one nobody holds */
    taskEXIT_CRITICAL(&orb_rmux);
}
static void orb_render_task(void *arg) {
    (void)arg;
    TickType_t start=xTaskGetTickCount();
    for(;;) {
        if(orb_ractive && esp_timer_get_time()-orb_rkick_us>200000) orb_ractive=0;   /* no UI asking: other page, off */
        if(!orb_ractive) { orb_rbusy=0; ulTaskNotifyTake(pdTRUE,portMAX_DELAY); start=xTaskGetTickCount(); continue; }
        orb_rbusy=1;
        orb_draw_frame();
        /* 19/12 m: one frame ahead of the screen. Measured 250 drawn for 125 shown: half the drawing was thrown
           away. Wait until the UI takes this frame (it notifies), then draw the next one, fresh for its next tick. */
        while(orb_ractive && orb_gr>=0) {
            ulTaskNotifyTake(pdTRUE,pdMS_TO_TICKS(50));
            if(esp_timer_get_time()-orb_rkick_us>200000) orb_ractive=0;
        }
        TickType_t period=pdMS_TO_TICKS(orb_budget_ok ? 40 : 100), now_t=xTaskGetTickCount();
        if(now_t-start>2*period) start=now_t;   /* 19/12 k: behind (a call took the CPU): start again, no catch-up burst (measured 90% CPU, 33 fps for 60 s) */
        vTaskDelayUntil(&start,period);   /* 25 fps; lean 10 fps (19/12 g: priority 1 measured worse, lag unchanged) */
    }
}
static int orb_render_start(void) {
    if(orb_rtask || orb_rfail) return orb_rtask!=NULL;
    if(xTaskCreatePinnedToCoreWithCaps(orb_render_task,"orbr",8192,NULL,1,&orb_rtask,tskNO_AFFINITY,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT)!=pdPASS) {
        orb_rtask=NULL; orb_rfail=1;
        ESP_LOGW("spykorbe","render task: not created, drawing on the UI thread");
        return 0;
    }
    ESP_LOGI("spykorbe","render task: frames drawn beside the UI (three grids, PSRAM stack)");
    return 1;
}
static void orb_grid_clear_all(void) {   /* stop the task, then all frames (pause, sleep) */
    orb_ractive=0;
    for(int i=0;i<60 && orb_rbusy;i++) vTaskDelay(pdMS_TO_TICKS(2));
    if(orb_rbusy) return;
    for(int k=0;k<3;k++) orb_fill(grid_mem[k]);
    orb_gr=-1;
}
""" + _a, 1)

_rep = [
 ("    for(int i=0;i<192*192;i++) grid[i]=bg;\n    if(sleeping) { last=-1; frame_t=-1; return; }\n",
  "    if(sleeping) { orb_grid_clear_all(); last=-1; frame_t=-1; return; }   /* s3_18.py 19/12 */\n"),
 ("            for(int i=0;i<192*192;i++) grid[i]=bg;\n            revision++; orb_paused=1;\n            ESP_LOGI(\"spykorbe\",\"Orbe paused (Muse avatar)\");",
  "            orb_grid_clear_all();   /* s3_18.py 19/12: all frames */\n            revision++; orb_paused=1;\n            ESP_LOGI(\"spykorbe\",\"Orbe paused (Muse avatar)\");"),
 ("    orb_t=pose->t;\n    core_on=orb_budget_ok && mapped_px>=192;   /* s3_18.py 19/12: crisp centres only with the smooth scaler */\n"
  "    scene_web(angle);   /* s3_18.py: the GENESIS look */\n"
  "    static unsigned frames, cost_sum, cost_max;\n    static int64_t report_at;\n"
  "    unsigned cost=(unsigned)(esp_timer_get_time()-t0);\n    frames++; cost_sum+=cost; if(cost>cost_max) cost_max=cost;\n",
  "    static unsigned frames, cost_sum, cost_max;\n    static int64_t report_at;\n"
  "    orb_rangle=angle; orb_t=pose->t; core_on=orb_budget_ok && mapped_px>=192;   /* read by the next frame drawn */\n    orb_rkick_us=esp_timer_get_time();\n"
  "    if(orb_render_start()) {   /* s3_18.py 19/12: drawn beside the UI */\n"
  "        if(!orb_ractive) { orb_ractive=1; xTaskNotifyGive(orb_rtask); }\n"
  "    } else orb_draw_frame();   /* as before: drawn here */\n"
  "    int shown=-1;\n"
  "    taskENTER_CRITICAL(&orb_rmux);\n"
  "    if(orb_gr>=0) { orb_gf=orb_gr; orb_gr=-1; shown=orb_gf; }\n"
  "    taskEXIT_CRITICAL(&orb_rmux);\n"
  "    if(shown>=0) { orb_front=grid_mem[shown]; core_front=shown; frames++; }   /* grid and centres together */\n"
  "    if(shown>=0 && orb_rtask) xTaskNotifyGive(orb_rtask);   /* s3_18.py 19/12 m: the render task draws the next */\n"
  "    cost_sum=orb_rcost_sum; cost_max=orb_rcost_max;\n"),
 ('"draw: %u frames/10s scene avg=%uus max=%uus scale=%uus/s%s",\n                               frames,cost_sum/frames,cost_max,orb_scale_us/10,orb_budget_ok?" smooth":" plain");',
  '"draw: %u frames/10s shown, %u drawn, render avg=%uus max=%uus scale=%uus/s%s",\n'
  '                               frames,orb_rframes,orb_rframes?cost_sum/orb_rframes:0,cost_max,orb_scale_us/10,orb_budget_ok?" smooth":" plain");'),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, (_p.count(_a), _a[:70])
    _p = _p.replace(_a, _b)
_a = "        report_at=t0+10000000LL; frames=cost_sum=cost_max=0; orb_scale_us=0;\n"
assert _p.count(_a) == 1
_p = _p.replace(_a, "        report_at=t0+10000000LL; frames=cost_sum=cost_max=0; orb_scale_us=0;\n        orb_rcost_sum=orb_rcost_max=orb_rframes=0;\n")
if '#include "freertos/idf_additions.h"' not in _p:
    _p = _p.replace('#include "freertos/queue.h"\n', '#include "freertos/queue.h"\n#include "freertos/idf_additions.h"\n', 1)
assert 'idf_additions.h' in _p
px.write_text(_p)

_t = sc.read_text()
_rep = [
 ("static volatile int core_front=-1;   /* the list of the frame on screen (-1: none) */\n",
  "static volatile int core_front=-1;   /* the list of the frame on screen (-1: none) */\nstatic TaskHandle_t orb_rtask;   /* s3_18.py 19/12: the render task (muse_pixel.c) */\n"),
 ("      if(orb_pulse_t0<0 && t-last>7 && fired>ema*1.8f+3) { orb_grow_req=.45f; last=t; }\n",
  "      if(orb_pulse_t0<0 && t-last>7 && fired>ema*1.8f+3 && orb_boost()) last=t;   /* 19/12: real neurons (gov.h) */\n"),
 ("    unsigned somas=(unsigned)(24+40*strength); if(somas>64) somas=64;\n",
  "    unsigned add=orb_grow_add, somas=add ? (unsigned)(20+8*log2f(1+add)+.5f) : (unsigned)(24+40*strength);   /* the page's formula */\n"
  "    orb_grow_add=0;\n    if(somas<20) somas=20;\n    if(somas>64) somas=64;\n"),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, (_t.count(_a), _a[:70])
    _t = _t.replace(_a, _b)
sc.write_text(_t)
_p = px.read_text()
_a = "        muse_face_render(pose); last=-1; return;"
assert _p.count(_a) == 1, _p.count(_a)
_p = _p.replace(_a, "        orb_ractive=0;   /* s3_18.py 19/12: no Orbe frames behind Muse's face */\n        muse_face_render(pose); last=-1; return;")
px.write_text(_p)
print('s3_18: render task beside the UI (three grids, swapped between refreshes); real neuron boosts drive the cloud')

# 19/12 d. Measured with the render task (cap-pipe): render 120-128 ms a frame, 4.5-7 fps shown. Muse's UI runs
# at priority 5 pinned to one core, LVGL's draw threads at 3: the render task at 1 waited behind all of them.
# And ~67k grid pixels a frame, mostly the original scene: its falloff disc (two blends per pixel over radius
# 69, ~30k, a division each) and the 200 neurons' glows (radius 5..9, ~30k). Now: the render task at
# priority 4 on the other core; the disc cached per colour and voice level and copied row by row; shine()
# from the weight tables (no division); the neurons' outer glows smaller, their centres crisp.
# Step A fix: with a population the brain does not step, its phase stayed put (stats every step, 5 Hz log).

_t = sc.read_text()
# shine() uses glow()'s tables for radii up to 12 (same weights up to rounding).
_a = "static void shine(int x,int y,int r,uint16_t c,unsigned a) {\n"
assert _t.count(_a) == 1
_t = _t.replace(_a, "static void glow(int x,int y,int r,uint16_t c,unsigned a);\n" + _a +
                "    if(r>=1 && r<=12) { glow(x,y,r,c,a); return; }   /* s3_18.py 19/12: tables, no division per pixel */\n", 1)
# The falloff disc: cached, then copied over the cleared grid.
_s = _t.index("    // Compact falloff.")
_e = _t.index("    // At rest there may be no spikes.")
_old = _t[_s:_e]
assert "light_at(96+x,94+y,0xffff,a/10);" in _old and "orb_voice*200" in _old, _old
_t = _t[:_s] + r"""    {   /* s3_18.py 19/12: the falloff disc, cached per colour, voice level and background, copied over the
           cleared grid (same blends as before: colour a, white a/10, a = d^2/420000 breathing with the voice) */
        static ORB_RAM uint16_t fall[139*139];
        static uint32_t key=~0u;
        unsigned vq=(unsigned)(orb_voice*8+.5f);
        uint32_t k=(uint32_t)color[dominant]^(vq<<16)^((uint32_t)bg<<20)^((uint32_t)bg>>12<<28);
        if(k!=key) {
            key=k;
            unsigned boost=256+vq*25;
            uint16_t c=color[dominant];
            for(int y=-69;y<=69;y++) for(int x=-69;x<=69;x++) {
                int d=4900-x*x-y*y;
                uint16_t p=bg;
                if(d>0) {
                    unsigned a=(unsigned)(d*d)/420000u*boost/256, w=a/10;
                    unsigned r=(p>>11)+(((c>>11)*a)>>8), g=((p>>5)&63)+((((c>>5)&63)*a)>>8), b=(p&31)+(((c&31)*a)>>8);
                    r=r>31?31:r; g=g>63?63:g; b=b>31?31:b;
                    r+=(31*w)>>8; g+=(63*w)>>8; b+=(31*w)>>8;
                    p=(uint16_t)(((r>31?31:r)<<11)|((g>63?63:g)<<5)|(b>31?31:b));
                }
                fall[(y+69)*139+x+69]=p;
            }
        }
        for(int y=0;y<139;y++) memcpy(&grid[(94-69+y)*192+96-69],&fall[y*139],139*sizeof(uint16_t));
    }
""" + _t[_e:]
# The 200 neurons: smaller outer glow, crisp centre.
_rep = [
 ("        shine(x,y,5+power/56,c,46+power/3);\n", "        shine(x,y,3+power/80,c,46+power/3);   /* s3_18.py 19/12: was 5+power/56 (~30k pixels a frame) */\n"),
 ("        light_at(x,y,0xffff,48+power*3/4);\n", "        core_add(halo[i].x,halo[i].y,0xffff,48+power*3/4,on ? 1 : 0);   /* s3_18.py 19/12: crisp */\n"),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, (_t.count(_a), _a[:60])
    _t = _t.replace(_a, _b)
sc.write_text(_t)

_p = px.read_text()
_rep = [
 ("    if(xTaskCreatePinnedToCoreWithCaps(orb_render_task,\"orbr\",8192,NULL,1,&orb_rtask,tskNO_AFFINITY,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT)!=pdPASS) {\n",
  "    /* Priority 4: under Muse's UI (5), over LVGL's draw threads (3); on the core the UI is not pinned to. */\n"
  "    if(xTaskCreatePinnedToCoreWithCaps(orb_render_task,\"orbr\",8192,NULL,4,&orb_rtask,xPortGetCoreID()^1,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT)!=pdPASS) {\n"),
 ("        if(orb_pop.n) { orb_pop_step(&orb_pop,in.u); pop_snapshot(&out); } else",
  "        if(orb_pop.n) { orb_pop_step(&orb_pop,in.u); pop_snapshot(&out); if(++brain.phase>=128) brain.phase=0; } else"),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, (_p.count(_a), _a[:60])
    _p = _p.replace(_a, _b)
px.write_text(_p)
print('s3_18: render task at priority 4 on the other core; falloff disc cached; shine from tables; smaller neuron glows, crisp centres; population phase')

# 19/12 e. The eleven faces, driven by the SNN and a world model only. The SNN's face rates are its latent
# state; a small world model of the faces (JEPA-style: it predicts in that latent space, not in pixels)
# predicts the next step's rates as a change from the last one (persistence is its baseline). The render,
# 25 fps, follows the predicted path between two neuron steps (10 Hz), and the next real step corrects it:
# no invented motion, and a face's edges brighten by how much the prediction missed. The planes move 2.5x
# further (0.14, convex and no edge below 0.18 up to 0.15: geo11 check). Its skill against persistence is
# logged. Plus the UI's own timing (ticks, interval, scale per tick), to see what still limits the frames
# shown, and one reader per copy of the view (UI thread, render task).

_p = px.read_text()
_rep = [
 ("    float rates[11], potential;\n",
  "    float rates[11], potential;\n    float pred[11], surprise[11];   /* s3_18.py 19/12 e: the faces' world model */\n    int64_t t_us; unsigned dt_us;\n"),
 ("static ORB_RAM OrbView view;   /* s3_18.py: -456 B internal */\n", "static ORB_RAM OrbView view;   /* s3_18.py: -456 B internal */\nstatic ORB_RAM OrbView view_ui;   /* s3_18.py 19/12 e: the UI thread's copy (view: the frame being drawn) */\n"),
 ("static QueueHandle_t inputs, frames;\n", r"""static QueueHandle_t inputs, frames;
/* s3_18.py 19/12 e: the faces' world model, in neuron time. Per face: the change to the next step, from
   its last change, its neighbours' mean minus its own rate, and its own rate; NLMS, 11x4 weights. */
static const uint16_t face_nb[11]={0x02e,0x05d,0x0b3,0x163,0x2c6,0x58d,0x31a,0x634,0x668,0x5d0,0x3a0};
static struct { float w[11][4], x[11][4], r[11], d[11], err[11], perr[11], gerr[11], lerr[11], gate[11], p[11]; int64_t t; float dt; unsigned seen; } fwm;
static void faces_step(OrbView *v) {
    int64_t now=esp_timer_get_time();
    float nbm[11];
    for(int f=0;f<11;f++) {
        float s=0; int k=0;
        for(int g=0;g<11;g++) if(face_nb[f]>>g&1) { s+=v->rates[g]; k++; }
        nbm[f]=k ? s/k : 0;
    }
    for(int f=0;f<11;f++) {
        float r=isfinite(v->rates[f]) ? v->rates[f] : 0, d=r-fwm.r[f];
        v->surprise[f]=0;
        if(fwm.seen) {   /* learn from the step just seen */
            float p=0, nx=1e-3f;
            for(int k=0;k<4;k++) { p+=fwm.w[f][k]*fwm.x[f][k]; nx+=fwm.x[f][k]*fwm.x[f][k]; }
            float e=d-p, eg=d-fwm.gate[f]*fwm.p[f], el=d-fwm.d[f];   /* raw, gated (what was shown), linear */
            for(int k=0;k<4;k++) fwm.w[f][k]+=.2f*e*fwm.x[f][k]/nx;
            fwm.err[f]+=.05f*(e*e-fwm.err[f]);
            fwm.perr[f]+=.05f*(d*d-fwm.perr[f]);
            fwm.gerr[f]+=.05f*(eg*eg-fwm.gerr[f]);
            fwm.lerr[f]+=.05f*(el*el-fwm.lerr[f]);
            v->surprise[f]=fminf(2.f,fabsf(eg)/(sqrtf(fwm.perr[f])+.02f));
            /* Confidence gate: the share of the change the model has earned, from its skill over
               persistence; no skill, no change predicted (persistence). */
            float sk=fwm.seen>=32 && fwm.perr[f]>1e-9f ? 1-fwm.err[f]/fwm.perr[f] : 0;
            fwm.gate[f]=sk<0 ? 0 : sk>1 ? 1 : sk;
        }
        float x[4]={.1f, fwm.seen ? d : 0, nbm[f]-r, r};
        float p=0;
        for(int k=0;k<4;k++) { fwm.x[f][k]=x[k]; p+=fwm.w[f][k]*x[k]; }
        float q=r+fwm.gate[f]*p;
        v->pred[f]=q<0 ? 0 : q>1 ? 1 : q;
        fwm.p[f]=p; fwm.d[f]=fwm.seen ? d : 0; fwm.r[f]=r;
    }
    if(fwm.seen) {
        float dt=(float)(now-fwm.t);
        fwm.dt+=(dt-fwm.dt)*(fwm.dt>0 ? .1f : 1.f);
    }
    fwm.t=now; v->t_us=now;
    v->dt_us=(unsigned)(fwm.dt<50000 ? 100000 : fwm.dt>500000 ? 500000 : fwm.dt);
    if(++fwm.seen%128==0) {
        /* 19/12 f: a face that does not move has no skill to show (was +1.00); pooled over moving faces. */
        char s[120]; int n=0, moving=0; float P=0, G=0, R=0, L=0, g=0;
        for(int f=0;f<11;f++) {
            int mv=fwm.perr[f]>1e-6f;
            float sk=mv ? 1-fwm.gerr[f]/fwm.perr[f] : 0;
            if(mv) { moving++; P+=fwm.perr[f]; G+=fwm.gerr[f]; R+=fwm.err[f]; L+=fwm.lerr[f]; }
            g+=fwm.gate[f];
            if(n<(int)sizeof(s)-8) n+=snprintf(s+n,sizeof(s)-n,mv ? " %+.2f" : "   .  ",sk);
        }
        ESP_LOGI("spykorbe","faces wm skill vs persistence (gated, per face):%s | pooled %d moving: gated=%+.3f raw=%+.3f linear=%+.3f gate=%.2f step=%ums",
                 s,moving,P>0?1-G/P:0,P>0?1-R/P:0,P>0?1-L/P:0,g/11,v->dt_us/1000);
    }
}
"""),
 ("        if(us>peak) peak=us;\n        xQueueOverwrite(frames,&out);\n",
  "        if(us>peak) peak=us;\n        faces_step(&out);   /* s3_18.py 19/12 e */\n        xQueueOverwrite(frames,&out);\n"),
 ("    xQueuePeek(frames,&view,0);\n}\n#else\nstatic void submit(const float *u) { orb_step(&brain,u); snapshot(&view); }",
  "    xQueuePeek(frames,&view_ui,0);   /* s3_18.py 19/12 e: the render task takes its own */\n}\n#else\nstatic void submit(const float *u) { orb_step(&brain,u); snapshot(&view); view_ui=view; }"),
 ("for(unsigned f=0;f<11;f++) activity+=view.rates[f];", "for(unsigned f=0;f<11;f++) activity+=view_ui.rates[f];"),
 ("orb_speed=sqrtf(view.potential)+3.f*sqrtf(activity/11.f);", "orb_speed=sqrtf(view_ui.potential)+3.f*sqrtf(activity/11.f);"),
 ("for(unsigned i=0;i<view.n;i++) spikes+=view.active[i]!=0;", "for(unsigned i=0;i<view_ui.n;i++) spikes+=view_ui.active[i]!=0;"),
 ("if(spikes>=2+view.n/25 && ", "if(spikes>=2+view_ui.n/25 && "),
 ("    grid=grid_mem[orb_gd];\n    orb_fill(grid);\n",
  "    xQueuePeek(frames,&view,0);   /* s3_18.py 19/12 e: this frame's neuron state, whole (S3: worker) */\n    grid=grid_mem[orb_gd];\n    orb_fill(grid);\n"),
 ("void muse_pixel_render(const muse_pose_t *pose) {\n",
  "static unsigned ui_ticks, ui_gap_sum, ui_gap_max;   /* s3_18.py 19/12 e: the UI loop's own pace */\n"
  "void muse_pixel_render(const muse_pose_t *pose) {\n"
  "    { static int64_t prev; int64_t n=esp_timer_get_time();\n"
  "      if(prev) { unsigned g=(unsigned)(n-prev); ui_gap_sum+=g; if(g>ui_gap_max) ui_gap_max=g; ui_ticks++; }\n"
  "      prev=n; }\n"),
 ("        report_at=t0+10000000LL; frames=cost_sum=cost_max=0; orb_scale_us=0;\n",
  "        if(report_at && ui_ticks) ESP_LOGI(\"spykorbe\",\"ui: %u ticks/10s, interval avg=%uus max=%uus, scale %uus/tick\",\n"
  "                                     ui_ticks,ui_gap_sum/ui_ticks,ui_gap_max,orb_scale_us/ui_ticks);\n"
  "        ui_ticks=ui_gap_sum=ui_gap_max=0;\n"
  "        report_at=t0+10000000LL; frames=cost_sum=cost_max=0; orb_scale_us=0;\n"),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, (_p.count(_a), _a[:70])
    _p = _p.replace(_a, _b)
px.write_text(_p)

_t = sc.read_text()
_rep = [
 ("static void facet(const OrbPoint *v,int f,int front) {\n",
  "static float face_r[11], face_s[11];   /* s3_18.py 19/12 e: the faces' rates on the predicted path, and surprise */\n"
  "static int64_t face_t; static float face_a=1;   /* 19/12 k: per-frame smoothing of the measured path */\n"
  "static float face_m;   /* 19/12 r: mean sqrt rate of the faces */\n"
  "static void facet(const OrbPoint *v,int f,int front) {\n"),
 ("    float strength=sqrtf(view.rates[f]);\n", "    float strength=sqrtf(face_r[f]);\n"),
 ("        ray(v[p[j]],v[p[(j+1)%count]],c,front?184+100*strength:66);\n",
  "        ray(v[p[j]],v[p[(j+1)%count]],c,front?184+100*strength+(int)(50*face_s[f]):66+(int)(30*face_s[f]));\n"),
 ("        drift[f]=.055f*sqrtf(view.rates[f]);\n",
  "        {   /* s3_18.py 19/12 e: from the last real step toward the world model's prediction, in step time */\n"
  "            float tau=view.dt_us ? (float)(esp_timer_get_time()-view.t_us)/view.dt_us : 0;\n"
  "            tau=tau<0 ? 0 : tau>1 ? 1 : tau;\n"
  "            float r=view.rates[f]+tau*(view.pred[f]-view.rates[f]);\n"
  "            r=r<0 ? 0 : r;\n"
  "            if(!f) {   /* 19/12 k: the shape jumped at each neuron step (5 Hz): follow it over ~0.15 s */\n"
  "                int64_t nw=esp_timer_get_time();\n"
  "                float d=face_t ? (nw-face_t)*1e-6f : 1;\n"
  "                face_t=nw; face_a=d>=1 ? 1 : 1-expf(-d/.15f);\n"
  "            }\n"
  "            face_r[f]+=(r-face_r[f])*face_a; face_s[f]+=(view.surprise[f]-face_s[f])*face_a;\n"
  "            /* 19/12 r: relative to the mean face (uniform activity used to swell the shell, not deform it), with\n"
  "               the surprise, held in 0..0.20 (geo11.py: convex up to 0.20). 0.14*sqrt(rate) gave 0.02-0.04: invisible. */\n"
  "            if(!f) { face_m=0; for(int g=0;g<11;g++) face_m+=sqrtf(face_r[g])*(1.f/11); }\n"
  "            { float dv=.08f+.5f*(sqrtf(face_r[f])-face_m)+.06f*face_s[f]; drift[f]=dv<0 ? 0 : dv>.2f ? .2f : dv; }\n"
  "        }\n"),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, (_t.count(_a), _a[:70])
    _t = _t.replace(_a, _b)
sc.write_text(_t)
print('s3_18: faces driven by the SNN and the faces world model (predicted path between steps, surprise on edges); UI pace logged')

# 19/12 g: the shell turns about an axis the neurons choose. Each face pulls the axis toward its
# normal by how much more it fires than the mean (its SNN rate on the world model's path) plus its
# surprise; the axis follows smoothly (no jump), the speed stays orb_speed (potential, activity).
# Uniform activity leaves the axis where it is. Spikes: each spiking neuron lights a spark on its
# own face, carried by the rotation, fading over ~0.3 s (a raster drawn on the eleven faces).
_t = sc.read_text()
_rep = [
 ("        core[i]=project(.62f*v[0],.62f*v[1],.62f*v[2],co,si);\n    }\n",
  "        float w[3];\n"
  "        for(int k=0;k<3;k++) w[k]=shell_R[3*k]*v[0]+shell_R[3*k+1]*v[1]+shell_R[3*k+2]*v[2];\n"
  "        core[i]=project(.62f*w[0],.62f*w[1],.62f*w[2],1,0);   /* s3_18.py 19/12 g */\n"
  "    }\n"),
 ("    // Intersect the three moving support planes at each exported vertex.\n",
  "    shell_turn();   /* s3_18.py 19/12 g: axis from the faces' activity */\n"
  "    // Intersect the three moving support planes at each exported vertex.\n"),
 ("    for(int f=0;f<11;f++) facet(core,f,1);\n",
  "    for(int f=0;f<11;f++) facet(core,f,1);\n"
  "    shell_sparks(color);   /* s3_18.py 19/12 g */\n"),
 ("static void scene(float angle) {\n",
  "static float shell_R[9]={1,0,0,0,1,0,0,0,1}, shell_ax[3]={0,1,0}, shell_n[11][3];\n"
  "static int64_t shell_t, shell_seen;\n"
  "static ORB_RAM uint8_t shell_glow[200];\n"
  "static void shell_turn(void) {\n"
  "    static int ready, frames;\n"
  "    if(!ready) {   /* face normals: centroid directions of the rest shell */\n"
  "        for(int f=0;f<11;f++) {\n"
  "            float c[3]={0}, l=0; int m=polygons[f][0];\n"
  "            for(int j=1;j<=m;j++) for(int k=0;k<3;k++) c[k]+=vertices[polygons[f][j]][k];\n"
  "            for(int k=0;k<3;k++) l+=c[k]*c[k];\n"
  "            l=sqrtf(l);\n"
  "            for(int k=0;k<3;k++) shell_n[f][k]=c[k]/l;\n"
  "        }\n"
  "        ready=1;\n"
  "    }\n"
  "    int64_t now=esp_timer_get_time();\n"
  "    float dt=shell_t ? (now-shell_t)*1e-6f : 0; shell_t=now;\n"
  "    if(dt>.2f) dt=.2f;\n"
  "    float mean=0, A[3]={0}, l=0;\n"
  "    for(int f=0;f<11;f++) mean+=face_r[f]/11;\n"
  "    for(int f=0;f<11;f++) { float wf=face_r[f]-mean+.15f*face_s[f]; for(int k=0;k<3;k++) A[k]+=wf*shell_n[f][k]; }\n"
  "    for(int k=0;k<3;k++) l+=A[k]*A[k];\n"
  "    l=sqrtf(l);\n"
  "    if(l>1e-3f) {\n"
  "        float d=0;\n"
  "        for(int k=0;k<3;k++) d+=A[k]*shell_ax[k];\n"
  "        float s=(d<0 ? -1 : 1)/l, g=fminf(1,dt*.8f), n=0;   /* keep the spin's sense, follow in ~1 s */\n"
  "        for(int k=0;k<3;k++) { shell_ax[k]+=(A[k]*s-shell_ax[k])*g; n+=shell_ax[k]*shell_ax[k]; }\n"
  "        n=sqrtf(n);\n"
  "        if(n>1e-6f) for(int k=0;k<3;k++) shell_ax[k]/=n;\n"
  "    }\n"
  "    float th=dt*orb_speed, c=cosf(th), s=sinf(th), x=shell_ax[0], y=shell_ax[1], z=shell_ax[2], C=1-c;\n"
  "    float D[9]={c+x*x*C, x*y*C-z*s, x*z*C+y*s,  y*x*C+z*s, c+y*y*C, y*z*C-x*s,  z*x*C-y*s, z*y*C+x*s, c+z*z*C};\n"
  "    float N[9];\n"
  "    for(int i=0;i<3;i++) for(int j=0;j<3;j++) N[3*i+j]=D[3*i]*shell_R[j]+D[3*i+1]*shell_R[3+j]+D[3*i+2]*shell_R[6+j];\n"
  "    memcpy(shell_R,N,sizeof N);\n"
  "    if(++frames%64==0) {   /* re-orthonormalise the rows (Gram-Schmidt) */\n"
  "        float *a=shell_R, *b=shell_R+3, *e=shell_R+6, q=0;\n"
  "        for(int k=0;k<3;k++) q+=a[k]*a[k];\n"
  "        q=sqrtf(q);\n"
  "        for(int k=0;k<3;k++) a[k]/=q;\n"
  "        q=0;\n"
  "        for(int k=0;k<3;k++) q+=a[k]*b[k];\n"
  "        for(int k=0;k<3;k++) b[k]-=q*a[k];\n"
  "        q=0;\n"
  "        for(int k=0;k<3;k++) q+=b[k]*b[k];\n"
  "        q=sqrtf(q);\n"
  "        for(int k=0;k<3;k++) b[k]/=q;\n"
  "        e[0]=a[1]*b[2]-a[2]*b[1]; e[1]=a[2]*b[0]-a[0]*b[2]; e[2]=a[0]*b[1]-a[1]*b[0];\n"
  "    }\n"
  "}\n"
  "static void shell_sparks(const uint16_t *color) {\n"
  "    static int64_t last; int64_t now=esp_timer_get_time();\n"
  "    float dt=last ? (now-last)*1e-6f : 0; last=now;\n"
  "    unsigned fade=(unsigned)(256*expf(-dt/.12f));\n"
  "    int fresh=view.t_us!=shell_seen; shell_seen=view.t_us;\n"
  "    unsigned n=view.n<200 ? view.n : 200;\n"
  "    for(unsigned i=0;i<n;i++) {\n"
  "        unsigned g=fresh && view.active[i] ? 255 : shell_glow[i]*fade>>8;\n"
  "        shell_glow[i]=(uint8_t)g;\n"
  "        if(g<12) continue;\n"
  "        int f=orb_face[i]; const int8_t *p=orb_pos+3*i;\n"
  "        float u[3], m=0, w[3];\n"
  "        for(int k=0;k<3;k++) { u[k]=shell_n[f][k]+.22f*p[k]/27.f; m+=u[k]*u[k]; }\n"
  "        m=.62f*.84f/sqrtf(m);   /* on the face, just under the shell */\n"
  "        for(int k=0;k<3;k++) w[k]=(shell_R[3*k]*u[0]+shell_R[3*k+1]*u[1]+shell_R[3*k+2]*u[2])*m;\n"
  "        OrbPoint q=project(w[0],w[1],w[2],1,0);\n"
  "        if(q.z>=0) continue;   /* 19/12 l: only the neurons on the visible side */\n"
  "        unsigned a=g;\n"
  "        shine((int)q.x,(int)q.y,2+g/90,color[f],a);\n"
  "        light_at((int)q.x,(int)q.y,0xffff,a*3/4);\n"
  "    }\n"
  "}\n"
  "static void scene(float angle) {\n"),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, (_t.count(_a), _a[:70])
    _t = _t.replace(_a, _b)
sc.write_text(_t)
print('s3_18: the shell turns about an axis chosen by the activity of the faces; spikes as sparks on their faces')

# 19/12 h: FreeRTOS run time stats for the task stopwatch (gov.h tstat_*): build options only.
dev.write_text(dev.read_text() + '\n# s3_18.py 19/12 h: task stopwatch\nCONFIG_FREERTOS_USE_TRACE_FACILITY=y\nCONFIG_FREERTOS_GENERATE_RUN_TIME_STATS=y\n')
print('s3_18: task stopwatch (FreeRTOS run time stats)')

# 19/12 i: the task stopwatch (cap-tstat) showed the cycle: in smooth mode orbr (p4) 62%, LVGL draw
# threads (p3) 43%+36%, lvgl (p5) 20%, lcd (p6) 17%, idle 3-5%; the neuron worker "orbe" runs at
# priority 1 under all of them, waits 176-214 ms, the governor goes lean, idle comes back, normal, again.
# Neuron time first: the worker (~3% CPU) goes to priority 5, above the render (4) and LVGL drawing (3).
edit(px, 'xTaskCreate(orb_worker,"orbe",4096,NULL,1,NULL)', 'xTaskCreate(orb_worker,"orbe",4096,NULL,5,NULL)')
print('s3_18: neuron worker at priority 5 (stopwatch 19/12)')

# 19/12 l: only the visible neurons. The halo neurons, their strongest synapse and their glow are drawn
# only on the near side of the sphere (depth < 0); the far side is no longer drawn (and costs nothing).
_t = sc.read_text()
_rep = [
 ("    for(unsigned i=0;i<view.n;i++) if(view.active[i] || view.charge[i]>96) {\n",
  "    for(unsigned i=0;i<view.n;i++) if((view.active[i] || view.charge[i]>96) && halo[i].z<0) {   /* s3_18.py 19/12 l: visible side */\n"),
 ("        int x=(int)halo[i].x,y=(int)halo[i].y,on=view.active[i];\n",
  "        if(halo[i].z>=0) continue;   /* s3_18.py 19/12 l: only the visible neurons */\n        int x=(int)halo[i].x,y=(int)halo[i].y,on=view.active[i];\n"),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, (_t.count(_a), _a[:70])
    _t = _t.replace(_a, _b)
sc.write_text(_t)
print('s3_18: only the visible neurons are drawn')

# 19/12 n: internal RAM fragmentation (cap-pace heap tracer): at boot muse_vm frees 18 KB while tun_tx is
# created inside that hole, and the largest internal block stays at 11.7 KB; the governor then runs 25 cells.
# Meta's own S3-206 profile (sdkconfig.muse-waveshare-s3-206) moves these stacks and allocations to PSRAM;
# this board meets the same conditions (code and rodata in PSRAM, FREERTOS_TASK_CREATE_ALLOW_EXT_MEM).
dev.write_text(dev.read_text() + '\n# s3_18.py 19/12 n: as the S3-206 profile, Muse stacks and setup tasks in PSRAM, allocations of 1 KiB and up prefer PSRAM\n'
               'CONFIG_MUSE_STACKS_IN_PSRAM=y\nCONFIG_HOMEHUB_SETUP_TASKS_IN_PSRAM=y\n')
# 1024 tried (psram build): internal 83 KB free, but LVGL's 1-4 KB objects went to PSRAM: drawing 55%+38% vs 43%+36%. Kept at 4096.
print('s3_18: Muse stacks and setup tasks in PSRAM, 1 KiB PSRAM threshold (S3-206 profile)')
# 19/12 o (negative, reverted): the scaler's two row buffers moved from the (now PSRAM) draw-thread stack to
# fixed internal slots: scale 480 ms/s and swdraw 55%+37% unchanged, internal block 34.8 -> 31.7 KB. Not kept.

# 19/12 p: a cheaper enlargement. The bilinear weights are rounded to quarters of a pixel, and each quarter is
# made of RGB565 averages ((a&b)+(((a^b)&0xF7DE)>>1)), two pixels per 32-bit word for the vertical pass,
# instead of a spread-and-multiply per pixel (measured 32.6 ms per UI tick, 480 ms of CPU per second).
_p = px.read_text()
_rep = [
 ("        uint16_t hrow[2][512];\n",
  "        uint16_t hrow[2][516] __attribute__((aligned(4)));   /* 19/12 p: word-aligned like dst */\n"
  "        const int off=(int)(((uintptr_t)dst>>1)&1);\n"),
 ("                uint16_t *h=hrow[slot];\n", "                uint16_t *h=hrow[slot]+off;\n"),
 ("                    int c0=lerp_at[x],c1=c0<191?c0+1:191;\n                    unsigned wx=lerp_w[x];\n"
  "                    uint32_t p=(a[c0]|((uint32_t)a[c0]<<16))&0x07E0F81Fu, q=(a[c1]|((uint32_t)a[c1]<<16))&0x07E0F81Fu;\n"
  "                    uint32_t v=((p*(32-wx)+q*wx)>>5)&0x07E0F81Fu;\n                    h[x-x0]=(uint16_t)(v|(v>>16));\n",
  "                    int c0=lerp_at[x],c1=c0<191?c0+1:191;\n                    unsigned qx=(lerp_w[x]+4u)>>3;   /* 0..4 quarters */\n"
  "                    uint32_t pa=a[c0], pb=a[c1], m=(pa&pb)+(((pa^pb)&0xF7DEu)>>1);\n"
  "                    uint32_t s1=qx<=1 ? pa : qx>=4 ? pb : m, s2=qx==0 ? pa : qx<=2 ? m : pb;\n"
  "                    h[x-x0]=(uint16_t)((s1&s2)+(((s1^s2)&0xF7DEu)>>1));\n"),
 ("            const uint16_t *top=hrow[r0&1],*bot=hrow[r1&1];\n",
  "            const uint16_t *top=hrow[r0&1]+off,*bot=hrow[r1&1]+off;\n"
  "            unsigned qy=(wy+4u)>>3;   /* 19/12 p: 0..4 quarters */\n"
  "            if(r0!=r1 && qy==4) { memcpy(dst,bot,w*sizeof(*dst)); if(cf>=0) core_row(dst,y,x0,x1,cf); continue; }\n"
  "            if(r0!=r1 && qy && (int)(((uintptr_t)dst>>1)&1)==off) {\n"
  "                int x=0;\n"
  "                if(off) { uint32_t t=top[0],b=bot[0],m=(t&b)+(((t^b)&0xF7DEu)>>1);\n"
  "                          uint32_t s=qy==1 ? t : qy==3 ? b : m; dst[0]=(uint16_t)((s&m)+(((s^m)&0xF7DEu)>>1)); x=1; }\n"
  "                const uint32_t *T=(const uint32_t*)(top+x),*B=(const uint32_t*)(bot+x); uint32_t *D=(uint32_t*)(dst+x);\n"
  "                int n=(w-x)>>1;\n"
  "                if(qy==2) for(int i=0;i<n;i++) { uint32_t t=T[i],b=B[i]; D[i]=(t&b)+(((t^b)&0xF7DEF7DEu)>>1); }\n"
  "                else { const uint32_t *S=qy==1 ? T : B;\n"
  "                    for(int i=0;i<n;i++) { uint32_t t=T[i],b=B[i],m=(t&b)+(((t^b)&0xF7DEF7DEu)>>1),s=S[i];\n"
  "                                           D[i]=(s&m)+(((s^m)&0xF7DEF7DEu)>>1); } }\n"
  "                x+=n<<1;\n"
  "                if(x<w) { uint32_t t=top[x],b=bot[x],m=(t&b)+(((t^b)&0xF7DEu)>>1);\n"
  "                          uint32_t s=qy==1 ? t : qy==3 ? b : m; dst[x]=(uint16_t)((s&m)+(((s^m)&0xF7DEu)>>1)); }\n"
  "                if(cf>=0) core_row(dst,y,x0,x1,cf);\n"
  "                continue;\n"
  "            }\n"
  "            if(!qy) wy=0;\n"),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, _a[:60]
    _p = _p.replace(_a, _b)
px.write_text(_p)
print('s3_18: enlargement by quarter-pixel RGB565 averages, two pixels per word')

# 19/12 q: where LVGL's drawing goes. Without the enlargement LVGL still takes ~53 ms of CPU a frame (cap-zoomtest).
# The display counts what it is asked to redraw (invalidated areas, after the even rounding), what goes to the
# panel (flushes), and how long each refresh and its rendering take; one log line every 10 s.
edit(b18, '/* The SH8601 and CO5300 need even-aligned update windows. */\nstatic void round_area(lv_event_t *e)\n{\n    lv_area_t *a = lv_event_get_param(e);\n    a->x1 &= ~1;\n    a->y1 &= ~1;\n    a->x2 |= 1;\n    a->y2 |= 1;\n}\n',
'''/* The SH8601 and CO5300 need even-aligned update windows. */
static volatile uint32_t m_inv_px, m_inv_n, m_inv_big, m_flush_px, m_flush_n, m_refr_n, m_render_n;
static volatile uint64_t m_refr_us, m_render_us;
static int64_t m_refr_t0, m_render_t0, m_log_at;
static void round_area(lv_event_t *e)
{
    lv_area_t *a = lv_event_get_param(e);
    a->x1 &= ~1;
    a->y1 &= ~1;
    a->x2 |= 1;
    a->y2 |= 1;
    uint32_t s = (uint32_t)lv_area_get_size(a);   /* s3_18.py 19/12 q */
    m_inv_px += s; m_inv_n++; if (s > 100000) m_inv_big++;
}
static void meter_ev(lv_event_t *e)   /* s3_18.py 19/12 q: LVGL's refresh, measured */
{
    lv_event_code_t c = lv_event_get_code(e);
    int64_t t = esp_timer_get_time();
    if (c == LV_EVENT_REFR_START) m_refr_t0 = t;
    else if (c == LV_EVENT_RENDER_START) m_render_t0 = t;
    else if (c == LV_EVENT_RENDER_READY) { if (m_render_t0) { m_render_us += t - m_render_t0; m_render_n++; } m_render_t0 = 0; }
    else if (c == LV_EVENT_FLUSH_START) { const lv_area_t *a = lv_event_get_param(e); if (a) { m_flush_px += lv_area_get_size(a); m_flush_n++; } }
    else if (c == LV_EVENT_REFR_READY) {
        if (m_refr_t0) { m_refr_us += t - m_refr_t0; m_refr_n++; }
        if (!m_log_at) m_log_at = t + 10000000LL;
        if (t >= m_log_at) {
            ESP_LOGI("spykorbe", "lvgl 10s: refr=%u avg=%uus render=%u avg=%uus | invalidated %u areas %u kpx (%u > 100k px) | flushed %u bands %u kpx",
                     (unsigned)m_refr_n, m_refr_n ? (unsigned)(m_refr_us / m_refr_n) : 0, (unsigned)m_render_n,
                     m_render_n ? (unsigned)(m_render_us / m_render_n) : 0, (unsigned)m_inv_n, (unsigned)(m_inv_px / 1000),
                     (unsigned)m_inv_big, (unsigned)m_flush_n, (unsigned)(m_flush_px / 1000));
            m_inv_px = m_inv_n = m_inv_big = m_flush_px = m_flush_n = m_refr_n = m_render_n = 0;
            m_refr_us = m_render_us = 0;
            m_log_at = t + 10000000LL;
        }
    }
}
''')
edit(b18, '    lv_display_add_event_cb(disp, round_area, LV_EVENT_INVALIDATE_AREA, NULL);\n',
'''    lv_display_add_event_cb(disp, round_area, LV_EVENT_INVALIDATE_AREA, NULL);
    lv_display_add_event_cb(disp, meter_ev, LV_EVENT_REFR_START, NULL);   /* s3_18.py 19/12 q */
    lv_display_add_event_cb(disp, meter_ev, LV_EVENT_REFR_READY, NULL);
    lv_display_add_event_cb(disp, meter_ev, LV_EVENT_RENDER_START, NULL);
    lv_display_add_event_cb(disp, meter_ev, LV_EVENT_RENDER_READY, NULL);
    lv_display_add_event_cb(disp, meter_ev, LV_EVENT_FLUSH_START, NULL);
''')
edit(b18, '#include "esp_log.h"\n', '#include "esp_log.h"\n#include "esp_timer.h"   /* s3_18.py 19/12 q */\n')
print('s3_18: LVGL refresh meter (invalidated, flushed, refresh and render times)')

# 19/12 s: redraw only a new frame. The lvgl meter (cap-lvmeter): 158 refreshes per 10 s, each the whole 352x352
# Orbe (124 kpx, 62 ms), for 94 new frames: muse_ui invalidated the canvas at every UI tick and the revision moved
# at every tick. The revision now moves with a new frame shown, a sleep/wake or a pause, and the UI invalidates
# the Orbe only when it moved (Muse's own face, revision 0, is invalidated as before).
edit(px, '    dirty=0;\n    off=sleeping;\n    revision++;\n',
         '    if(dirty || sleeping!=off) revision++;   /* s3_18.py 19/12 s: a new frame moves it too (below) */\n    dirty=0;\n    off=sleeping;\n')
edit(px, '    if(shown>=0) { orb_front=grid_mem[shown]; core_front=shown; frames++; }   /* grid and centres together */\n',
         '    if(shown>=0) { orb_front=grid_mem[shown]; core_front=shown; frames++; revision++; }   /* grid and centres together; 19/12 s */\n')
edit(px, '    } else orb_draw_frame();   /* as before: drawn here */\n',
         '    } else { orb_draw_frame(); revision++; }   /* as before: drawn here (19/12 s: a new frame) */\n')
edit(ui, '    if (render_builtin && (!muse_board->epaper || mode != s_last_epaper_pose)) {\n'
         '        muse_pixel_render(&pose);\n        invalidate_muse();\n',
         '    if (render_builtin && (!muse_board->epaper || mode != s_last_epaper_pose)) {\n'
         '        extern unsigned orb_revision(void);   /* s3_18.py 19/12 s: the Orbe redraws a new frame only */\n'
         '        unsigned orb_r0 = orb_revision();\n'
         '        muse_pixel_render(&pose);\n'
         '        if (!orb_revision() || orb_revision() != orb_r0) invalidate_muse();\n')
print('s3_18: the Orbe is redrawn only when a new frame is shown')
