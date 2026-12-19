#pragma once
// Minimal host mock of the ESP-IDF HFP Audio Gateway API used by plus2_hfp.c.
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include "esp_err.h"
typedef uint8_t esp_bd_addr_t[6];
typedef enum { ESP_HF_CONNECTION_STATE_DISCONNECTED, ESP_HF_CONNECTION_STATE_CONNECTING,
  ESP_HF_CONNECTION_STATE_CONNECTED, ESP_HF_CONNECTION_STATE_SLC_CONNECTED,
  ESP_HF_CONNECTION_STATE_DISCONNECTING } esp_hf_connection_state_t;
typedef enum { ESP_HF_AUDIO_STATE_DISCONNECTED, ESP_HF_AUDIO_STATE_CONNECTING,
  ESP_HF_AUDIO_STATE_CONNECTED, ESP_HF_AUDIO_STATE_CONNECTED_MSBC } esp_hf_audio_state_t;
typedef enum { ESP_HF_CONNECTION_STATE_EVT, ESP_HF_AUDIO_STATE_EVT, ESP_HF_CIND_RESPONSE_EVT,
  ESP_HF_IND_UPDATE_EVT, ESP_HF_COPS_RESPONSE_EVT, ESP_HF_CLCC_RESPONSE_EVT,
  ESP_HF_UNAT_RESPONSE_EVT, ESP_HF_VOLUME_CONTROL_EVT, ESP_HF_ATA_RESPONSE_EVT,
  ESP_HF_CHUP_RESPONSE_EVT, ESP_HF_BVRA_RESPONSE_EVT, ESP_HF_DIAL_EVT, ESP_HF_OTHER_EVT } esp_hf_cb_event_t;
enum { ESP_HF_VR_STATE_DISABLED, ESP_HF_VR_STATE_ENABLED };
enum { ESP_HF_VOLUME_TYPE_SPK, ESP_HF_VOLUME_TYPE_MIC };
enum { ESP_HF_CURRENT_CALL_DIRECTION_OUTGOING, ESP_HF_CURRENT_CALL_STATUS_ACTIVE = 0,
  ESP_HF_CURRENT_CALL_MODE_VOICE = 0, ESP_HF_CURRENT_CALL_MPTY_TYPE_SINGLE = 0 };
enum { ESP_HF_IND_TYPE_CALL = 1 };
enum { ESP_HF_CALL_ADDR_TYPE_UNKNOWN = 0x81 };
typedef union {
  struct { esp_bd_addr_t remote_bda; esp_hf_connection_state_t state; } conn_stat;
  struct { esp_bd_addr_t remote_addr; esp_hf_audio_state_t state; } audio_stat;
  struct { esp_bd_addr_t remote_addr; } cind_rep, ind_upd, cops_rep, clcc_rep, unat_rep, chup_rep;
  struct { esp_bd_addr_t remote_addr; int value; } vra_rep;
  struct { int type; int volume; } volume_control;
} esp_hf_cb_param_t;
typedef void (*esp_hf_cb_t)(esp_hf_cb_event_t, esp_hf_cb_param_t *);
typedef void (*esp_hf_incoming_data_cb_t)(const uint8_t *, uint32_t);
typedef uint32_t (*esp_hf_outgoing_data_cb_t)(uint8_t *, uint32_t);
extern esp_hf_cb_t host_cb;
extern unsigned host_slc_connects, host_slc_disconnects, host_sco_connects, host_sco_disconnects, host_ciev_call;
static inline esp_err_t esp_hf_ag_register_callback(esp_hf_cb_t cb) { host_cb = cb; return ESP_OK; }
static inline esp_err_t esp_hf_ag_init(void) { return ESP_OK; }
static inline esp_err_t esp_hf_ag_slc_connect(esp_bd_addr_t a) { (void)a; host_slc_connects++; return ESP_OK; }
static inline esp_err_t esp_hf_ag_slc_disconnect(esp_bd_addr_t a) { (void)a; host_slc_disconnects++; return ESP_OK; }
static inline esp_err_t esp_hf_ag_audio_connect(esp_bd_addr_t a) { (void)a; host_sco_connects++; return ESP_OK; }
static inline esp_err_t esp_hf_ag_audio_disconnect(esp_bd_addr_t a) { (void)a; host_sco_disconnects++; return ESP_OK; }
static inline esp_err_t esp_hf_ag_register_data_callback(esp_hf_incoming_data_cb_t i, esp_hf_outgoing_data_cb_t o) { (void)i; (void)o; return ESP_OK; }
static inline void esp_hf_ag_outgoing_data_ready(void) {}
static inline esp_err_t esp_hf_ag_ciev_report(esp_bd_addr_t a, int type, int v) { (void)a; if (type == ESP_HF_IND_TYPE_CALL) host_ciev_call = v; return ESP_OK; }
static inline esp_err_t esp_hf_ag_cind_response(esp_bd_addr_t a, int c, int cs, int ns, int sig, int roam, int batt, int held) { (void)a;(void)c;(void)cs;(void)ns;(void)sig;(void)roam;(void)batt;(void)held; return ESP_OK; }
static inline esp_err_t esp_hf_ag_cops_response(esp_bd_addr_t a, const char *n) { (void)a; (void)n; return ESP_OK; }
static inline esp_err_t esp_hf_ag_clcc_response(esp_bd_addr_t a, int i, int d, int s, int m, int mp, const char *n, int t) { (void)a;(void)i;(void)d;(void)s;(void)m;(void)mp;(void)n;(void)t; return ESP_OK; }
static inline esp_err_t esp_hf_ag_unknown_at_send(esp_bd_addr_t a, const char *s) { (void)a; (void)s; return ESP_OK; }
static inline esp_err_t esp_hf_ag_vra_control(esp_bd_addr_t a, int v) { (void)a; (void)v; return ESP_OK; }
