"""ESP32 Plus2: Wi-Fi hands-free calls alongside regular long-press notes."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) / 'components/muse'
call = root / 'muse_voice_call.cpp'
chat = root / 'muse_chat_session.cpp'
files = {p: p.read_text() for p in (call, chat)}

def change(p, old, new):
    if files[p].count(old) != 1:
        raise SystemExit(f"Unexpected SDK source in {p}: {old}")
    files[p] = files[p].replace(old, new)

# This profile uses tap-to-call. Do not allocate the two 5 s rings used only
# by the StopWatch's push-to-talk calls. A regular voice note has its own queue.
change(call, '(MUSE_VC_MIC_RATE * 2 * 6)      /* 6 s of held audio while a PTT call connects */',
       '(MUSE_VC_MIC_RATE * 2 + 1)     /* 1 s, plus FreeRTOS reserved byte */')
change(call, '(MUSE_VC_MIC_RATE * 2 * 2) /* 2 s of mic backlog in a hands-free call */',
       '(CALL_IN_BYTES - 1)')
change(call, '(MUSE_VC_MIC_RATE * 2 * 4)     /* 4 s of reply */',
       '(MUSE_VC_MIC_RATE * 2 * 2 + 1) /* 2 s plus reserved byte */')
change(call, '#define OUT_ROOM ((MUSE_SESSION_FRAME_MAX + MUSE_VC_LINE_MAX) / 2 + 1024)',
       '''#define OUT_ROOM ((MUSE_SESSION_FRAME_MAX + MUSE_VC_LINE_MAX) / 2 + 1024)
static_assert(CALL_OUT_BYTES - 1 >= OUT_ROOM, "receive would block forever");''')
change(call, 'if (r->len + n > DEFER_SAMPLES)', 'if (!r->buf || r->len + n > DEFER_SAMPLES)')
a = files[call].index('extern "C" void muse_voice_call_start_ptt(void)')
b = files[call].index('extern "C" void muse_voice_call_set_talking', a)
files[call] = files[call][:a] + '''extern "C" void muse_voice_call_start_ptt(void)
{
    ESP_LOGW(TAG, "PTT calls unavailable on Plus2, use tap-to-call");
}

''' + files[call][b:]
change(call, 'return heap_caps_malloc_prefer(n, 2, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT, MALLOC_CAP_DEFAULT);',
       'return heap_caps_malloc(n, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);')
change(call, '''    s_defer.buf = static_cast<int16_t *>(big_alloc(DEFER_SAMPLES * sizeof(int16_t)));
    s_wait.buf = static_cast<int16_t *>(big_alloc(DEFER_SAMPLES * sizeof(int16_t)));''',
       '    // The Plus2 uses hands-free calls exclusively.')
change(call, '|| !s_gate || !s_defer.buf || !s_wait.buf) {', '''|| !s_gate) {
        if (s_events) vQueueDeleteWithCaps(s_events);
        if (s_in) vStreamBufferDeleteWithCaps(s_in);
        if (s_out) vStreamBufferDeleteWithCaps(s_out);
        s_events = nullptr;
        s_in = s_out = nullptr;
        free(s_turns); s_turns = nullptr;
        free(s_line_buf); s_line_buf = nullptr;
        free(s_caption_text); s_caption_text = nullptr;
        free(s_caption_cues); s_caption_cues = nullptr;
        free(s_dec); s_dec = nullptr;
        free(s_pcm); s_pcm = nullptr;
        free(s_gate); s_gate = nullptr;''')
change(call, '    s_inited = true;', '''    ESP_LOGI(TAG, "orb_call ready=1 psram=%u largest=%u",
        (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
        (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM));
    s_inited = true;''')

# Stock replies contain captions only. Defer the unused third-party TTS
# buffer until data actually arrives. The USB MP3 test has a separate buffer.
change(chat, 's_turn.mp3 = static_cast<uint8_t *>(psram_alloc(MP3_BUF));', 's_turn.mp3 = nullptr;')
change(chat, '!s_turn.chunk || !s_turn.mp3 ||', '!s_turn.chunk ||')
change(chat, 'static void tts_data(const uint8_t *data, size_t len)\n{', '''static void tts_data(const uint8_t *data, size_t len)
{
    if (!s_turn.mp3) {
        s_turn.mp3 = static_cast<uint8_t *>(psram_alloc(MP3_BUF));
        if (!s_turn.mp3) {
            ESP_LOGW(TAG, "TTS buffer unavailable");
            return;
        }
    }''')
for path, text in files.items():
    path.write_text(text)
