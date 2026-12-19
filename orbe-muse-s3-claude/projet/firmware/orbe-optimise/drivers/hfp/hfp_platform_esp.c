// Adaptateur ESP-IDF du pilote HFP portable (hfp_ag.c, M4.5).
// Non compile contre le vrai SDK ici (pas de toolchain Xtensa/ESP-IDF) ; il est
// verifie en compilation contre deux jeux d'en-tetes :
//   - bluetooth/host_stubs (API historique, IDF <= 5.4) ;
//   - tests/idf_v603_stub (signatures exactes d'ESP-IDF 6.0.3, Voice over HCI).
//
// Constat d'audit (angle mort A9) : ESP-IDF 6.0.3 a retire du header public
// esp_hf_ag_register_data_callback() et esp_hf_ag_outgoing_data_ready(), tout en
// gardant leur implementation sous CONFIG_BT_HFP_AUDIO_DATA_PATH_HCI. L'API
// publique est desormais esp_hf_ag_register_audio_data_callback(),
// esp_hf_ag_audio_buff_alloc/free() et esp_hf_ag_audio_data_send(). La branche
// 6.0.3 ci-dessous utilise cette API ; l'original M4.5 ne compile pas contre
// le header 6.0.3 sans declarations supplementaires.
#include "hfp_ag.h"

#if defined(ESP_PLATFORM)

#include <string.h>

#include "esp_attr.h"
#include "esp_err.h"
#include "esp_hf_ag_api.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "muse_state.h"

#if defined(__has_include)
#if __has_include("esp_idf_version.h")
#include "esp_idf_version.h"
#endif
#endif
#if defined(ESP_IDF_VERSION_MAJOR) && \
    (ESP_IDF_VERSION_MAJOR > 5 || (ESP_IDF_VERSION_MAJOR == 5 && ESP_IDF_VERSION_MINOR >= 5))
#define ORBE_HFP_IDF_AUDIO_V2 1
#else
#define ORBE_HFP_IDF_AUDIO_V2 0
#endif

static const char *TAG = "orbe_hfp";
static hfp_ag_t g_ag;
// Meme placement que l'original : tampons PCM en PSRAM (EXT_RAM_BSS_ATTR).
static EXT_RAM_BSS_ATTR int16_t g_mic[HFP_SAMPLES];
static EXT_RAM_BSS_ATTR int16_t g_ear[HFP_SAMPLES];

static int op_slc_connect(void *ctx, const uint8_t addr[6]) {
    (void)ctx;
    return esp_hf_ag_slc_connect((uint8_t *)addr);
}
static int op_slc_disconnect(void *ctx, const uint8_t addr[6]) {
    (void)ctx;
    return esp_hf_ag_slc_disconnect((uint8_t *)addr);
}
static int op_audio_connect(void *ctx, const uint8_t addr[6]) {
    (void)ctx;
    return esp_hf_ag_audio_connect((uint8_t *)addr);
}
static int op_audio_disconnect(void *ctx, const uint8_t addr[6]) {
    (void)ctx;
    return esp_hf_ag_audio_disconnect((uint8_t *)addr);
}

#if ORBE_HFP_IDF_AUDIO_V2
static hfp_rx_cb_t g_rx;
static hfp_tx_cb_t g_tx;
static int g_audio_cb_registered;
static uint16_t g_preferred_frame_size;

// Callback audio IDF >= 5.5 (Voice over HCI) : recoit une trame, la transmet au
// pilote, libere le tampon, puis tire une trame sortante et l'envoie. Un
// paquet sortant par paquet entrant reproduit le rythme de l'ancien callback
// "outgoing_data_ready" (le slot SCO reste cadence par le controleur).
static void on_audio_data(esp_hf_sync_conn_hdl_t sync_conn_hdl, esp_hf_audio_buff_t *audio_buf,
                          bool is_bad_frame) {
    if (!audio_buf) return;
    if (!is_bad_frame && g_rx && audio_buf->data && audio_buf->data_len)
        g_rx(audio_buf->data, audio_buf->data_len);
    esp_hf_ag_audio_buff_free(audio_buf);
    if (!g_tx) return;
    uint16_t size = g_preferred_frame_size ? g_preferred_frame_size : 240;
    esp_hf_audio_buff_t *out = esp_hf_ag_audio_buff_alloc(size);
    if (!out) return;
    uint32_t n = g_tx(out->data, size);
    if (n > size) n = size;
    if (n) {
        out->data_len = (uint16_t)n;
        if (esp_hf_ag_audio_data_send(sync_conn_hdl, out) != ESP_OK)
            esp_hf_ag_audio_buff_free(out);
    } else {
        esp_hf_ag_audio_buff_free(out);
    }
}

static int op_register_data_callback(void *ctx, hfp_rx_cb_t rx, hfp_tx_cb_t tx) {
    (void)ctx;
    g_rx = rx;
    g_tx = tx;
    if (!g_audio_cb_registered) {
        esp_err_t e = esp_hf_ag_register_audio_data_callback(on_audio_data);
        if (e != ESP_OK) return e;
        g_audio_cb_registered = 1;
    }
    return 0;
}
static void op_outgoing_data_ready(void *ctx) {
    (void)ctx;
    // En V2 l'envoi est declenche par on_audio_data (API push).
}
#else
static int op_register_data_callback(void *ctx, hfp_rx_cb_t rx, hfp_tx_cb_t tx) {
    (void)ctx;
    // IDF <= 5.4 : les signatures portables sont identiques aux callbacks ESP-IDF.
    return esp_hf_ag_register_data_callback(rx, tx);
}
static void op_outgoing_data_ready(void *ctx) {
    (void)ctx;
    esp_hf_ag_outgoing_data_ready();
}
#endif

static int op_ciev_report(void *ctx, const uint8_t addr[6], int type, int value) {
    (void)ctx;
    return esp_hf_ag_ciev_report((uint8_t *)addr, type, value);
}
static int op_cind_response(void *ctx, const uint8_t addr[6], int call, int call_setup, int ntk, int signal,
                            int roaming, int battery, int held) {
    (void)ctx;
    return esp_hf_ag_cind_response((uint8_t *)addr, call, call_setup, ntk, signal, roaming, battery, held);
}
static int op_cops_response(void *ctx, const uint8_t addr[6], const char *name) {
    (void)ctx;
    return esp_hf_ag_cops_response((uint8_t *)addr, (char *)name);
}
static int op_clcc_response(void *ctx, const uint8_t addr[6], int index, int dir, int status, int mode, int mpty,
                            const char *number, int type) {
    (void)ctx;
    return esp_hf_ag_clcc_response((uint8_t *)addr, index, dir, status, mode, mpty, (char *)number, type);
}
static int op_unknown_at(void *ctx, const uint8_t addr[6], const char *response) {
    (void)ctx;
    return esp_hf_ag_unknown_at_send((uint8_t *)addr, (char *)response);
}
static int op_vra_control(void *ctx, const uint8_t addr[6], int enable) {
    (void)ctx;
    return esp_hf_ag_vra_control((uint8_t *)addr, enable);
}
static void op_nudge(void *ctx) {
    (void)ctx;
    muse_state_nudge();
}
static int64_t op_now_us(void *ctx) {
    (void)ctx;
    return esp_timer_get_time();
}
static void op_delay_ms(void *ctx, unsigned ms) {
    (void)ctx;
    vTaskDelay(pdMS_TO_TICKS(ms) + 1);
}
static void op_log(void *ctx, hfp_log_level_t level, const char *msg) {
    (void)ctx;
    if (level == HFP_LOG_WARN || level == HFP_LOG_ERROR) ESP_LOGW(TAG, "%s", msg);
    else ESP_LOGI(TAG, "%s", msg);
}
static unsigned op_battery_pct(void *ctx) {
    (void)ctx;
    int battery = muse_state_power().battery_pct;
    return battery > 0 ? (unsigned)battery : 0u;
}

static const hfp_platform_t g_platform = {
    .ctx = 0,
    .slc_connect = op_slc_connect,
    .slc_disconnect = op_slc_disconnect,
    .audio_connect = op_audio_connect,
    .audio_disconnect = op_audio_disconnect,
    .register_data_callback = op_register_data_callback,
    .outgoing_data_ready = op_outgoing_data_ready,
    .ciev_report = op_ciev_report,
    .cind_response = op_cind_response,
    .cops_response = op_cops_response,
    .clcc_response = op_clcc_response,
    .unknown_at = op_unknown_at,
    .vra_control = op_vra_control,
    .nudge = op_nudge,
    .now_us = op_now_us,
    .delay_ms = op_delay_ms,
    .log = op_log,
    .battery_pct = op_battery_pct,
};

static void on_hf_event(esp_hf_cb_event_t evt, esp_hf_cb_param_t *p) {
    switch (evt) {
    case ESP_HF_CONNECTION_STATE_EVT:
        hfp_ag_slc_state(&g_ag, p->conn_stat.remote_bda, (hfp_slc_state_t)p->conn_stat.state);
        break;
    case ESP_HF_AUDIO_STATE_EVT:
#if ORBE_HFP_IDF_AUDIO_V2
        if (p->audio_stat.state == ESP_HF_AUDIO_STATE_CONNECTED ||
            p->audio_stat.state == ESP_HF_AUDIO_STATE_CONNECTED_MSBC) {
            g_preferred_frame_size = p->audio_stat.preferred_frame_size;
        }
#endif
        hfp_ag_audio_state(&g_ag, p->audio_stat.remote_addr, (hfp_audio_state_t)p->audio_stat.state);
        break;
    case ESP_HF_VOLUME_CONTROL_EVT:
        hfp_ag_volume_control(&g_ag, (int)p->volume_control.type, p->volume_control.volume);
        break;
    case ESP_HF_ATA_RESPONSE_EVT:
        hfp_ag_ata_response(&g_ag);
        break;
    case ESP_HF_CHUP_RESPONSE_EVT:
        hfp_ag_chup_response(&g_ag, p->chup_rep.remote_addr);
        break;
    case ESP_HF_BVRA_RESPONSE_EVT:
        hfp_ag_bvra_response(&g_ag, p->vra_rep.remote_addr, (int)p->vra_rep.value);
        break;
    case ESP_HF_DIAL_EVT:
        hfp_ag_dial_event(&g_ag);
        break;
    case ESP_HF_CIND_RESPONSE_EVT:
        hfp_ag_cind_request(&g_ag, p->cind_rep.remote_addr);
        break;
    case ESP_HF_IND_UPDATE_EVT:
        hfp_ag_ind_update(&g_ag, p->ind_upd.remote_addr);
        break;
    case ESP_HF_COPS_RESPONSE_EVT:
        hfp_ag_cops_request(&g_ag, p->cops_rep.remote_addr);
        break;
    case ESP_HF_CLCC_RESPONSE_EVT:
        hfp_ag_clcc_request(&g_ag, p->clcc_rep.remote_addr);
        break;
    case ESP_HF_UNAT_RESPONSE_EVT:
        hfp_ag_unat_request(&g_ag, p->unat_rep.remote_addr);
        break;
    default:
        break;
    }
}

// --- API compatible plus2_hfp.h M4.5 (memes symboles que la source generee) ---
esp_err_t plus2_hfp_init(void) {
    if (hfp_ag_init(&g_ag, &g_platform) != 0) return ESP_FAIL;
    if (hfp_ag_attach_buffers(&g_ag, g_mic, g_ear) != 0) return ESP_FAIL;
    esp_err_t e = esp_hf_ag_register_callback(on_hf_event);
    return e == ESP_OK ? esp_hf_ag_init() : e;
}
void plus2_hfp_select(uint8_t *addr) { hfp_ag_select(&g_ag, addr); }
void plus2_hfp_cancel(void) { hfp_ag_cancel(&g_ag); }
void plus2_hfp_tick(void) { hfp_ag_tick(&g_ag); }
void plus2_hfp_stats(void) { hfp_ag_stats_log(&g_ag); }
bool plus2_hfp_busy(void) { return hfp_ag_busy(&g_ag); }
void plus2_hfp_call(bool active) { hfp_ag_call(&g_ag, active); }
bool plus2_hfp_read(int16_t *samples, size_t frames) { return hfp_ag_read(&g_ag, samples, frames); }
bool plus2_hfp_write(const int16_t *samples, size_t frames, int volume) {
    return hfp_ag_write(&g_ag, samples, frames, volume);
}
void plus2_hfp_flush(void) { hfp_ag_flush(&g_ag); }
bool plus2_take_key(bool in_call) { return hfp_ag_take_key(&g_ag, in_call); }
void plus2_route_set(unsigned mode) { hfp_ag_route_set(&g_ag, mode); }
unsigned plus2_route_get(void) { return hfp_ag_route_get(&g_ag); }

#endif // ESP_PLATFORM
