"""Plus2 only, applied to the pinned disposable Muse source."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) / "components/muse"
board = root / "boards/board_m5stack_stickc_plus2.c"
voice = root / "muse_voice.c"
audio = root / "muse_audio.c"
files = {p: p.read_text() for p in (board, voice, audio)}

def change(p, old, new):
    if files[p].count(old) != 1:
        raise SystemExit(f"Unexpected source in {p}: {old}")
    files[p] = files[p].replace(old, new)

change(voice, "    muse_audio_selftest();", """    muse_audio_selftest();
    if (muse_settings_speaker_on() && muse_settings_volume() > 0) {
        muse_audio_chirp(1);
    }""")
change(audio, "        bool mute = mirror_only || !muse_settings_speaker_on() || muse_motion_quiet();",
"""        bool mute = mirror_only || !muse_settings_speaker_on() || muse_motion_quiet();
        static int previous_mute = -1;
        if (previous_mute != (int)mute) {
            previous_mute = mute;
            ESP_LOGI(TAG, "orb_audio mute=%d mirror=%d quiet=%d", mute, mirror_only, muse_motion_quiet());
        }""")
change(board, "    const int16_t *in = (const int16_t *)data;", """    const int16_t *in = (const int16_t *)data;
    static unsigned samples, peak, output_peak;""")
change(board, "            int cur = in[2 * i] * SPK_GAIN;   /* both slots carry the same sample */",
"""            // Boost quiet syllables at high volume, with a continuous soft knee.
            // Zero stays zero and the modulator never receives clipped peaks.
            int sample = in[2 * i];
            unsigned a = sample < 0 ? -sample : sample;
            unsigned drive = a * SPK_GAIN * 3u;
            unsigned y = drive;
            if (drive > 12000u) {
                unsigned excess = drive - 12000u;
                y = 12000u + (20767u * excess) / (20767u + excess);
            }
            int cur = sample < 0 ? -(int)y : (int)y;
            if (a > peak) peak = a;
            if (y > output_peak) output_peak = y;""")
change(board, "&wrote, portMAX_DELAY) != ESP_OK) {", """&wrote, portMAX_DELAY) != ESP_OK ||
            wrote != (out - bits) * sizeof(bits[0])) {
            ESP_LOGE(TAG, "orb_audio write_failed=1");""")
change(board, "        in += 2 * n;", """        samples += n;
        if (samples >= MUSE_AUDIO_RATE / 4) {
            ESP_LOGI(TAG, "orb_audio peak=%u out=%u frames=%u", peak, output_peak, samples);
            samples = peak = output_peak = 0;
        }
        in += 2 * n;""")
for p, data in files.items():
    p.write_text(data)
