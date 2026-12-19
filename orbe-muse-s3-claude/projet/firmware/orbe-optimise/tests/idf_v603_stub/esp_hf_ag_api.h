// Stub de compilation reproduisant les signatures publiques HFP AG
// d'ESP-IDF v6.0.3 (verifiees sur
// https://raw.githubusercontent.com/espressif/esp-idf/v6.0.3/components/bt/host/bluedroid/api/include/api/esp_hf_ag_api.h
// et esp_hf_defs.h). Les anciennes fonctions esp_hf_ag_register_data_callback()
// et esp_hf_ag_outgoing_data_ready() en sont volontairement ABSENTES.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"

typedef uint8_t esp_bd_addr_t[6];
typedef uint16_t esp_hf_sync_conn_hdl_t;

typedef enum {
    ESP_HF_CONNECTION_STATE_DISCONNECTED,
    ESP_HF_CONNECTION_STATE_CONNECTING,
    ESP_HF_CONNECTION_STATE_CONNECTED,
    ESP_HF_CONNECTION_STATE_SLC_CONNECTED,
    ESP_HF_CONNECTION_STATE_DISCONNECTING
} esp_hf_connection_state_t;
typedef enum {
    ESP_HF_AUDIO_STATE_DISCONNECTED,
    ESP_HF_AUDIO_STATE_CONNECTING,
    ESP_HF_AUDIO_STATE_CONNECTED,
    ESP_HF_AUDIO_STATE_CONNECTED_MSBC
} esp_hf_audio_state_t;
typedef enum {
    ESP_HF_CONNECTION_STATE_EVT,
    ESP_HF_AUDIO_STATE_EVT,
    ESP_HF_CIND_RESPONSE_EVT,
    ESP_HF_IND_UPDATE_EVT,
    ESP_HF_COPS_RESPONSE_EVT,
    ESP_HF_CLCC_RESPONSE_EVT,
    ESP_HF_UNAT_RESPONSE_EVT,
    ESP_HF_VOLUME_CONTROL_EVT,
    ESP_HF_ATA_RESPONSE_EVT,
    ESP_HF_CHUP_RESPONSE_EVT,
    ESP_HF_BVRA_RESPONSE_EVT,
    ESP_HF_DIAL_EVT,
    ESP_HF_PKT_STAT_NUMS_GET_EVT,
    ESP_HF_PROF_STATE_EVT,
    ESP_HF_OTHER_EVT
} esp_hf_cb_event_t;
typedef enum { ESP_HF_VR_STATE_DISABLED = 0, ESP_HF_VR_STATE_ENABLED } esp_hf_vr_state_t;
typedef enum { ESP_HF_VOLUME_CONTROL_TARGET_SPK = 0, ESP_HF_VOLUME_CONTROL_TARGET_MIC } esp_hf_volume_control_target_t;
typedef enum { ESP_HF_IND_TYPE_CALL = 1, ESP_HF_IND_TYPE_CALLSETUP, ESP_HF_IND_TYPE_SERVICE,
               ESP_HF_IND_TYPE_SIGNAL, ESP_HF_IND_TYPE_ROAM, ESP_HF_IND_TYPE_BATTCHG,
               ESP_HF_IND_TYPE_CALLHELD } esp_hf_ind_type_t;
typedef enum { ESP_HF_CURRENT_CALL_DIRECTION_OUTGOING = 0, ESP_HF_CURRENT_CALL_DIRECTION_INCOMING } esp_hf_current_call_direction_t;
typedef enum { ESP_HF_CURRENT_CALL_STATUS_ACTIVE = 0, ESP_HF_CURRENT_CALL_STATUS_HELD } esp_hf_current_call_status_t;
typedef enum { ESP_HF_CURRENT_CALL_MODE_VOICE = 0, ESP_HF_CURRENT_CALL_MODE_DATA } esp_hf_current_call_mode_t;
typedef enum { ESP_HF_CURRENT_CALL_MPTY_TYPE_SINGLE = 0, ESP_HF_CURRENT_CALL_MPTY_TYPE_MULTI } esp_hf_current_call_mpty_type_t;
typedef enum { ESP_HF_CALL_ADDR_TYPE_UNKNOWN = 0x81 } esp_hf_call_addr_type_t;
typedef enum { ESP_HF_CALL_STATUS_NO_CALLS = 0, ESP_HF_CALL_STATUS_CALL_IN_PROGRESS } esp_hf_call_status_t;
typedef enum { ESP_HF_CALL_SETUP_STATUS_IDLE = 0 } esp_hf_call_setup_status_t;
typedef enum { ESP_HF_NETWORK_STATE_NOT_AVAILABLE = 0, ESP_HF_NETWORK_STATE_AVAILABLE } esp_hf_network_state_t;
typedef enum { ESP_HF_ROAMING_STATUS_INACTIVE = 0, ESP_HF_ROAMING_STATUS_ACTIVE } esp_hf_roaming_status_t;
typedef enum { ESP_HF_CALL_HELD_STATUS_NONE = 0 } esp_hf_call_held_status_t;

typedef struct {
    uint16_t buff_size;
    uint16_t data_len;
    uint8_t *data;
} esp_hf_audio_buff_t;

typedef union {
    struct { esp_bd_addr_t remote_bda; esp_hf_connection_state_t state; } conn_stat;
    struct {
        esp_bd_addr_t remote_addr;
        esp_hf_audio_state_t state;
        esp_hf_sync_conn_hdl_t sync_conn_handle;
        uint16_t preferred_frame_size;
    } audio_stat;
    struct { esp_bd_addr_t remote_addr; } cind_rep, ind_upd, cops_rep, clcc_rep, unat_rep, chup_rep;
    struct { esp_bd_addr_t remote_addr; esp_hf_vr_state_t value; } vra_rep;
    struct { esp_hf_volume_control_target_t type; int volume; } volume_control;
} esp_hf_cb_param_t;

typedef void (*esp_hf_cb_t)(esp_hf_cb_event_t event, esp_hf_cb_param_t *param);
typedef void (*esp_hf_ag_audio_data_cb_t)(esp_hf_sync_conn_hdl_t sync_conn_hdl, esp_hf_audio_buff_t *audio_buf,
                                          bool is_bad_frame);

esp_err_t esp_hf_ag_register_callback(esp_hf_cb_t callback);
esp_err_t esp_hf_ag_init(void);
esp_err_t esp_hf_ag_slc_connect(esp_bd_addr_t remote_bda);
esp_err_t esp_hf_ag_slc_disconnect(esp_bd_addr_t remote_bda);
esp_err_t esp_hf_ag_audio_connect(esp_bd_addr_t remote_bda);
esp_err_t esp_hf_ag_audio_disconnect(esp_bd_addr_t remote_bda);
esp_err_t esp_hf_ag_ciev_report(esp_bd_addr_t remote_addr, esp_hf_ind_type_t ind_type, int value);
esp_err_t esp_hf_ag_cind_response(esp_bd_addr_t remote_addr, esp_hf_call_status_t call_state,
                                  esp_hf_call_setup_status_t call_setup_state, esp_hf_network_state_t ntk_state,
                                  int signal, esp_hf_roaming_status_t roam, int batt_lev,
                                  esp_hf_call_held_status_t call_held_status);
esp_err_t esp_hf_ag_cops_response(esp_bd_addr_t remote_addr, char *name);
esp_err_t esp_hf_ag_clcc_response(esp_bd_addr_t remote_addr, int index, esp_hf_current_call_direction_t dir,
                                  esp_hf_current_call_status_t current_call_state,
                                  esp_hf_current_call_mode_t mode, esp_hf_current_call_mpty_type_t mpty,
                                  char *number, esp_hf_call_addr_type_t type);
esp_err_t esp_hf_ag_unknown_at_send(esp_bd_addr_t remote_addr, char *unat);
esp_err_t esp_hf_ag_vra_control(esp_bd_addr_t remote_bda, esp_hf_vr_state_t value);
esp_err_t esp_hf_ag_register_audio_data_callback(esp_hf_ag_audio_data_cb_t callback);
esp_hf_audio_buff_t *esp_hf_ag_audio_buff_alloc(uint16_t size);
void esp_hf_ag_audio_buff_free(esp_hf_audio_buff_t *audio_buf);
esp_err_t esp_hf_ag_audio_data_send(esp_hf_sync_conn_hdl_t sync_conn_hdl, esp_hf_audio_buff_t *audio_buf);
