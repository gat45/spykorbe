// The ESP-IDF 6.0.3 source encoder derives its PCM input from this same
// configuration. ESP_A2D_REPORT_SNK_CODEC_CAPS_EVT only reports possibilities.
// Call on the application task after STARTED, never in the PCM callback.
#include "common/bt_target.h"
#include "stack/a2d_api.h"
#include "stack/a2d_sbc.h"
#include "bta/bta_av_api.h"
#include "bta/bta_av_sbc.h"
#include "btc_av_co.h"

unsigned plus2_sbc_format(unsigned *channels)
{
    tA2D_SBC_CIE cfg;
    UINT16 mtu;
    if (!bta_av_co_audio_get_sbc_config(&cfg, &mtu) || mtu == 0xffff) return 0;
    switch (cfg.ch_mode) {
    case A2D_SBC_IE_CH_MD_MONO: *channels = 1; break;
    case A2D_SBC_IE_CH_MD_DUAL:
    case A2D_SBC_IE_CH_MD_STEREO:
    case A2D_SBC_IE_CH_MD_JOINT: *channels = 2; break;
    default: return 0;
    }
    switch (cfg.samp_freq) {
    case A2D_SBC_IE_SAMP_FREQ_16: return 16000;
    case A2D_SBC_IE_SAMP_FREQ_32: return 32000;
    case A2D_SBC_IE_SAMP_FREQ_44: return 44100;
    case A2D_SBC_IE_SAMP_FREQ_48: return 48000;
    default: return 0;
    }
}
