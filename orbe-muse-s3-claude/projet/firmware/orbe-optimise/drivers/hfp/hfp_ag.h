// Passerelle HFP Audio Gateway (cote ESP32) - pilote C11 portable.
// Portage fidele de la version M4.5 generee de m5stick-plus2/bluetooth/plus2_hfp.c
// (base + plus2_quiet.py + plus2_keys.py + plus2_route.py + plus2_exclusive.py).
// La logique d'etat est identique ; les appels ESP-IDF passent par une table
// d'operations (hfp_platform_t) pour etre testable sur hote et analysable par REA.
//
// Machine d'etat (voir rea/REA-DRIVERS.md) :
//   route == HFP + select() -> enabled ; SLC_CONNECTED -> slc = true
//   call(true) : requested = (route == HFP) ; tick() demande le SCO (CIEV call=1)
//   audio connecte (CVSD 8 kHz ou mSBC 16 kHz) -> rate = 8000 | 16000
//   perte SCO en appel : retry <= 3, puis garde 8 s -> cancel()
//   appel termine : requested = false -> tick() coupe le SCO (CIEV call=0)
//   touche casque (BVRA/CHUP) : start_ms / stop_key / sco_ms, fenetre 1500 ms
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "hfp_pcm.h"

#ifdef __cplusplus
extern "C" {
#endif

enum {
    HFP_IND_TYPE_CALL = 1,
    HFP_SCO_RETRIES_MAX = 3,
    HFP_SCO_GUARD_US = 8000000,
    HFP_KEY_WINDOW_MS = 1500,
};

// Routes (memes valeurs que ROUTE_LOCAL/ROUTE_HFP/ROUTE_MUSIC de plus2_hfp.h).
enum {
    HFP_ROUTE_LOCAL = 0,
    HFP_ROUTE_HFP = 1,
    HFP_ROUTE_MUSIC = 2,
};

// Etats de reconnaissance vocale (AT+BVRA), memes valeurs qu'ESP-IDF.
enum {
    HFP_VR_DISABLED = 0,
    HFP_VR_ENABLED = 1,
};

// Parametres AT+CLCC (memes valeurs qu'ESP-IDF, cf. rea/REA-DRIVERS.md §5).
enum {
    HFP_CALL_DIR_OUTGOING = 0,
    HFP_CALL_STATUS_ACTIVE = 0,
    HFP_CALL_MODE_VOICE = 0,
    HFP_CALL_MPTY_SINGLE = 0,
    HFP_CALL_ADDR_TYPE_UNKNOWN = 0x81,
};

typedef enum {
    HFP_SLC_DISCONNECTED = 0,
    HFP_SLC_CONNECTING = 1,
    HFP_SLC_CONNECTED = 2,
    HFP_SLC_SLC_CONNECTED = 3,
    HFP_SLC_DISCONNECTING = 4,
} hfp_slc_state_t;

typedef enum {
    HFP_AUDIO_DISCONNECTED = 0,
    HFP_AUDIO_CONNECTING = 1,
    HFP_AUDIO_CONNECTED = 2,
    HFP_AUDIO_CONNECTED_MSBC = 3,
} hfp_audio_state_t;

typedef enum {
    HFP_LOG_ERROR = 1,
    HFP_LOG_WARN = 2,
    HFP_LOG_INFO = 3,
} hfp_log_level_t;

typedef void (*hfp_rx_cb_t)(const uint8_t *buf, uint32_t bytes);
typedef uint32_t (*hfp_tx_cb_t)(uint8_t *buf, uint32_t bytes);

// Table d'operations : 0 = succes (ESP_OK), autre = erreur.
// Les parametres reprennent exactement ceux de l'API esp_hf_ag_* d'ESP-IDF v6.0
// (verifie sur release/v6.0, cf. rea/REA-DRIVERS.md §5).
typedef struct hfp_platform {
    void *ctx;
    int (*slc_connect)(void *ctx, const uint8_t addr[6]);
    int (*slc_disconnect)(void *ctx, const uint8_t addr[6]);
    int (*audio_connect)(void *ctx, const uint8_t addr[6]);
    int (*audio_disconnect)(void *ctx, const uint8_t addr[6]);
    int (*register_data_callback)(void *ctx, hfp_rx_cb_t rx, hfp_tx_cb_t tx);
    void (*outgoing_data_ready)(void *ctx);
    int (*ciev_report)(void *ctx, const uint8_t addr[6], int type, int value);
    // Les 7 indicateurs de esp_hf_ag_cind_response() : call, call_setup, ntk
    // (reseau dispo = 1), signal, roaming, battery, call_held.
    int (*cind_response)(void *ctx, const uint8_t addr[6], int call, int call_setup, int ntk, int signal,
                         int roaming, int battery, int held);
    int (*cops_response)(void *ctx, const uint8_t addr[6], const char *name);
    // index 1..n pour une entree, index 0 = terminateur (OK).
    int (*clcc_response)(void *ctx, const uint8_t addr[6], int index, int dir, int status, int mode, int mpty,
                         const char *number, int type);
    // response = NULL -> "ERROR" par defaut (comportement d'origine).
    int (*unknown_at)(void *ctx, const uint8_t addr[6], const char *response);
    int (*vra_control)(void *ctx, const uint8_t addr[6], int enable);
    void (*nudge)(void *ctx);
    int64_t (*now_us)(void *ctx);
    void (*delay_ms)(void *ctx, unsigned ms);
    void (*log)(void *ctx, hfp_log_level_t level, const char *msg);
    unsigned (*battery_pct)(void *ctx);
} hfp_platform_t;

typedef struct hfp_stats {
    unsigned armed, slc, call, rate;
    unsigned packets, mic, active, tx;
    unsigned rx_lost, tx_lost, rx_short, tx_short;
    // Diagnostics M4.5 (plus2_quiet.py / plus2_keys.py).
    unsigned route, gains, answers, hangups, assistants, dials;
    unsigned out_nonzero, out_above256, out_peak;
} hfp_stats_t;

typedef struct hfp_ag {
    const hfp_platform_t *pf;
    uint8_t peer[6];
    // Etat partage entre taches (comme l'original) : atomics C11.
    atomic_bool enabled, slc, requested, capture, flush, sco_lost;
    atomic_bool stop_key;
    atomic_uint route;
    atomic_uint start_ms, sco_ms;
    atomic_uint rate, packets, consumed, speech, played;
    atomic_uint gains, answers, hangups, assistants, dials;
    atomic_uint tx_nonzero, tx_loud, tx_peak;
    bool pending, closing;
    unsigned sco_retries;
    int64_t since;
    HfpQueue rx, tx;
    // Tampons internes par defaut ; hfp_ag_attach_buffers() permet de les placer
    // ailleurs (ex. EXT_RAM_BSS_ATTR en PSRAM sur la carte, comme l'original).
    int16_t mic[HFP_SAMPLES];
    int16_t ear[HFP_SAMPLES];
} hfp_ag_t;

// Initialise l'etat (un seul AG actif par appareil, comme l'API ESP-IDF).
int hfp_ag_init(hfp_ag_t *ag, const hfp_platform_t *pf);
// Variante avec tampons PCM externes (doivent rester valides tant que ag vit).
int hfp_ag_attach_buffers(hfp_ag_t *ag, int16_t *mic, int16_t *ear);
void hfp_ag_fill_stats(const hfp_ag_t *ag, hfp_stats_t *out);
void hfp_ag_stats_log(hfp_ag_t *ag);

// API compatible plus2_hfp.h (M4.5).
void hfp_ag_select(hfp_ag_t *ag, const uint8_t addr[6]);
void hfp_ag_cancel(hfp_ag_t *ag);
void hfp_ag_call(hfp_ag_t *ag, bool active);
bool hfp_ag_busy(const hfp_ag_t *ag);
void hfp_ag_tick(hfp_ag_t *ag);
bool hfp_ag_read(hfp_ag_t *ag, int16_t *samples, size_t frames);
bool hfp_ag_write(hfp_ag_t *ag, const int16_t *samples, size_t frames, int volume);
void hfp_ag_flush(hfp_ag_t *ag);
bool hfp_ag_take_key(hfp_ag_t *ag, bool in_call);
void hfp_ag_route_set(hfp_ag_t *ag, unsigned mode);
unsigned hfp_ag_route_get(const hfp_ag_t *ag);

// Evenements du callback HFP (l'adaptateur ESP-IDF les traduit).
void hfp_ag_slc_state(hfp_ag_t *ag, const uint8_t addr[6], hfp_slc_state_t state);
void hfp_ag_audio_state(hfp_ag_t *ag, const uint8_t addr[6], hfp_audio_state_t state);
void hfp_ag_cind_request(hfp_ag_t *ag, const uint8_t addr[6]);
void hfp_ag_ind_update(hfp_ag_t *ag, const uint8_t addr[6]);
void hfp_ag_cops_request(hfp_ag_t *ag, const uint8_t addr[6]);
void hfp_ag_clcc_request(hfp_ag_t *ag, const uint8_t addr[6]);
void hfp_ag_unat_request(hfp_ag_t *ag, const uint8_t addr[6]);
void hfp_ag_volume_control(hfp_ag_t *ag, int type, int volume);
void hfp_ag_ata_response(hfp_ag_t *ag);
void hfp_ag_chup_response(hfp_ag_t *ag, const uint8_t addr[6]);
void hfp_ag_bvra_response(hfp_ag_t *ag, const uint8_t addr[6], int value);
void hfp_ag_dial_event(hfp_ag_t *ag);

#ifdef __cplusplus
}
#endif
