// NimBLE host API subset, implemented on Bluedroid (dual mode, ESP32).
// Only what Muse's ble_server.c and muse_ble.c use. Same names, same layouts
// where callers read fields, so those files compile unchanged.
//
// Threading: every NimBLE callback (GAP events, GATT access, npl events and
// callouts, sync/reset) runs on ONE host task, as with NimBLE. Bluedroid
// callbacks are copied and queued to that task.
//
// Addresses: ble_addr_t.val is little-endian (NimBLE). esp_bd_addr_t is
// big-endian (Bluedroid). Conversion happens only inside nimble_compat.c.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include "esp_err.h"
#include "sdkconfig.h"

#ifdef __cplusplus
extern "C" {
#endif

/* ---- configuration ---------------------------------------------------- */
#ifndef CONFIG_BT_SMP_MAX_BONDS
#define CONFIG_BT_SMP_MAX_BONDS 3
#endif
#define MYNEWT_VAL(x) MYNEWT_VAL_##x
#define MYNEWT_VAL_BLE_STORE_MAX_BONDS CONFIG_BT_SMP_MAX_BONDS
/* One phone link, like the Plus2 NimBLE profile (Bluedroid: BTDM_CTRL_BLE_MAX_CONN=1). */
#ifndef CONFIG_BT_NIMBLE_MAX_CONNECTIONS
#define CONFIG_BT_NIMBLE_MAX_CONNECTIONS 1
#endif
#define BLE_STORE_MAX_BONDS CONFIG_BT_SMP_MAX_BONDS

/* ---- error codes (NimBLE ble_hs.h) ------------------------------------ */
#define BLE_HS_EAGAIN 1
#define BLE_HS_EALREADY 2
#define BLE_HS_EINVAL 3
#define BLE_HS_EMSGSIZE 4
#define BLE_HS_ENOENT 5
#define BLE_HS_ENOMEM 6
#define BLE_HS_ENOTCONN 7
#define BLE_HS_ENOTSUP 8
#define BLE_HS_EAPP 9
#define BLE_HS_EBADDATA 10
#define BLE_HS_EOS 11
#define BLE_HS_ECONTROLLER 12
#define BLE_HS_ETIMEOUT 13
#define BLE_HS_EDONE 14
#define BLE_HS_EBUSY 15
#define BLE_HS_EREJECT 16
#define BLE_HS_EUNKNOWN 17
#define BLE_HS_EROLE 18
#define BLE_HS_ETIMEOUT_HCI 19
#define BLE_HS_ENOMEM_EVT 20
#define BLE_HS_ENOADDR 21
#define BLE_HS_ENOTSYNCED 22
#define BLE_HS_EAUTHEN 23
#define BLE_HS_EAUTHOR 24
#define BLE_HS_EENCRYPT 25
#define BLE_HS_EENCRYPT_KEY_SZ 26
#define BLE_HS_ESTORE_CAP 27
#define BLE_HS_ESTORE_FAIL 28
#define BLE_HS_EPREEMPTED 29
#define BLE_HS_EDISABLED 30
#define BLE_HS_ESTALLED 31
#define BLE_HS_ERR_ATT_BASE 0x100
#define BLE_HS_ERR_HCI_BASE 0x200
#define BLE_HS_HCI_ERR(x) (BLE_HS_ERR_HCI_BASE + (x))
#define BLE_HS_ERR_SM_US_BASE 0x400
#define BLE_HS_ERR_SM_PEER_BASE 0x500
#define BLE_HS_FOREVER INT32_MAX
#define BLE_HS_CONN_HANDLE_NONE 0xffff

/* HCI reasons (ble_hs.h / hci_common.h) */
#define BLE_ERR_AUTH_FAIL 0x05
#define BLE_ERR_REM_USER_CONN_TERM 0x13
#define BLE_ERR_CONN_TERM_LOCAL 0x16

/* ATT errors (ble_att.h) */
#define BLE_ATT_ERR_INVALID_HANDLE 0x01
#define BLE_ATT_ERR_READ_NOT_PERMITTED 0x02
#define BLE_ATT_ERR_WRITE_NOT_PERMITTED 0x03
#define BLE_ATT_ERR_INVALID_PDU 0x04
#define BLE_ATT_ERR_INSUFFICIENT_AUTHEN 0x05
#define BLE_ATT_ERR_REQ_NOT_SUPPORTED 0x06
#define BLE_ATT_ERR_INVALID_OFFSET 0x07
#define BLE_ATT_ERR_INSUFFICIENT_AUTHOR 0x08
#define BLE_ATT_ERR_PREPARE_QUEUE_FULL 0x09
#define BLE_ATT_ERR_ATTR_NOT_FOUND 0x0a
#define BLE_ATT_ERR_ATTR_NOT_LONG 0x0b
#define BLE_ATT_ERR_INSUFFICIENT_KEY_SZ 0x0c
#define BLE_ATT_ERR_INVALID_ATTR_VALUE_LEN 0x0d
#define BLE_ATT_ERR_UNLIKELY 0x0e
#define BLE_ATT_ERR_INSUFFICIENT_ENC 0x0f
#define BLE_ATT_ERR_UNSUPPORTED_GROUP 0x10
#define BLE_ATT_ERR_INSUFFICIENT_RES 0x11
#define BLE_ATT_ERR_VALUE_NOT_ALLOWED 0x13

/* ---- addresses -------------------------------------------------------- */
#define BLE_ADDR_PUBLIC 0x00
#define BLE_ADDR_RANDOM 0x01
#define BLE_ADDR_PUBLIC_ID 0x02
#define BLE_ADDR_RANDOM_ID 0x03
#define BLE_OWN_ADDR_PUBLIC 0x00
#define BLE_OWN_ADDR_RANDOM 0x01
typedef struct { uint8_t type; uint8_t val[6]; } ble_addr_t;
static inline int ble_addr_cmp(const ble_addr_t *a, const ble_addr_t *b)
{
    int t = (int)a->type - (int)b->type;
    return t ? t : memcmp(a->val, b->val, sizeof(a->val));
}

/* ---- UUIDs ------------------------------------------------------------ */
enum { BLE_UUID_TYPE_16 = 16, BLE_UUID_TYPE_32 = 32, BLE_UUID_TYPE_128 = 128 };
typedef struct { uint8_t type; } ble_uuid_t;
typedef struct { ble_uuid_t u; uint16_t value; } ble_uuid16_t;
typedef struct { ble_uuid_t u; uint32_t value; } ble_uuid32_t;
typedef struct { ble_uuid_t u; uint8_t value[16]; } ble_uuid128_t;
typedef union { ble_uuid_t u; ble_uuid16_t u16; ble_uuid32_t u32; ble_uuid128_t u128; } ble_uuid_any_t;
#define BLE_UUID16_INIT(uuid16) { .u = { .type = BLE_UUID_TYPE_16 }, .value = (uuid16) }
#define BLE_UUID32_INIT(uuid32) { .u = { .type = BLE_UUID_TYPE_32 }, .value = (uuid32) }
#define BLE_UUID128_INIT(...) { .u = { .type = BLE_UUID_TYPE_128 }, .value = { __VA_ARGS__ } }
#define BLE_UUID16_DECLARE(uuid16) ((const ble_uuid_t *)(&(ble_uuid16_t)BLE_UUID16_INIT(uuid16)))
#define BLE_UUID16(u) ((ble_uuid16_t *)(u))
#define BLE_UUID32(u) ((ble_uuid32_t *)(u))
#define BLE_UUID128(u) ((ble_uuid128_t *)(u))
int ble_uuid_cmp(const ble_uuid_t *a, const ble_uuid_t *b);

/* ---- mbufs (flat, single segment) -------------------------------------- */
struct os_mbuf {
    uint8_t *om_data;
    uint16_t om_len;
    uint16_t om_cap;
    uint8_t om_buf[];
};
#define OS_MBUF_PKTLEN(om) ((om)->om_len)
struct os_mbuf *nc_mbuf_alloc(uint16_t cap);
int os_mbuf_append(struct os_mbuf *om, const void *data, uint16_t len);
int os_mbuf_copydata(const struct os_mbuf *om, int off, int len, void *dst);
int os_mbuf_free_chain(struct os_mbuf *om);
struct os_mbuf *ble_hs_mbuf_from_flat(const void *buf, uint16_t len);
int ble_hs_mbuf_to_flat(const struct os_mbuf *om, void *flat, uint16_t max_len, uint16_t *out_copy_len);

/* ---- npl: events, queue, callouts ------------------------------------- */
typedef uint32_t ble_npl_time_t;   /* milliseconds */
struct ble_npl_event;
typedef void ble_npl_event_fn(struct ble_npl_event *ev);
struct ble_npl_event { ble_npl_event_fn *fn; void *arg; volatile bool queued; };
struct ble_npl_eventq { void *q; };
struct ble_npl_callout { void *timer; struct ble_npl_event ev; struct ble_npl_eventq *evq; };
void ble_npl_event_init(struct ble_npl_event *ev, ble_npl_event_fn *fn, void *arg);
void ble_npl_event_deinit(struct ble_npl_event *ev);
void *ble_npl_event_get_arg(struct ble_npl_event *ev);
void ble_npl_eventq_put(struct ble_npl_eventq *evq, struct ble_npl_event *ev);
void ble_npl_callout_init(struct ble_npl_callout *co, struct ble_npl_eventq *evq, ble_npl_event_fn *fn, void *arg);
int ble_npl_callout_reset(struct ble_npl_callout *co, ble_npl_time_t ticks);
void ble_npl_callout_stop(struct ble_npl_callout *co);
static inline ble_npl_time_t ble_npl_time_ms_to_ticks32(uint32_t ms) { return ms; }
struct ble_npl_eventq *nimble_port_get_dflt_eventq(void);

/* ---- port ------------------------------------------------------------- */
esp_err_t nimble_port_init(void);
esp_err_t nimble_port_deinit(void);
void nimble_port_run(void);
int nimble_port_stop(void);
typedef void TaskFunction_nc(void *);
void nimble_port_freertos_init(TaskFunction_nc *host_task_fn);
void nimble_port_freertos_deinit(void);

/* ---- GATT server -------------------------------------------------------- */
#define BLE_GATT_SVC_TYPE_END 0
#define BLE_GATT_SVC_TYPE_PRIMARY 1
#define BLE_GATT_SVC_TYPE_SECONDARY 2
typedef uint16_t ble_gatt_chr_flags;
#define BLE_GATT_CHR_F_BROADCAST 0x0001
#define BLE_GATT_CHR_F_READ 0x0002
#define BLE_GATT_CHR_F_WRITE_NO_RSP 0x0004
#define BLE_GATT_CHR_F_WRITE 0x0008
#define BLE_GATT_CHR_F_NOTIFY 0x0010
#define BLE_GATT_CHR_F_INDICATE 0x0020
#define BLE_GATT_CHR_F_AUTH_SIGN_WRITE 0x0040
#define BLE_GATT_CHR_F_RELIABLE_WRITE 0x0080
#define BLE_GATT_CHR_F_AUX_WRITE 0x0100
#define BLE_GATT_CHR_F_READ_ENC 0x0200
#define BLE_GATT_CHR_F_READ_AUTHEN 0x0400
#define BLE_GATT_CHR_F_READ_AUTHOR 0x0800
#define BLE_GATT_CHR_F_WRITE_ENC 0x1000
#define BLE_GATT_CHR_F_WRITE_AUTHEN 0x2000
#define BLE_GATT_CHR_F_WRITE_AUTHOR 0x4000
#define BLE_GATT_ACCESS_OP_READ_CHR 0
#define BLE_GATT_ACCESS_OP_WRITE_CHR 1
#define BLE_GATT_ACCESS_OP_READ_DSC 2
#define BLE_GATT_ACCESS_OP_WRITE_DSC 3
#define BLE_GATT_REGISTER_OP_SVC 1
#define BLE_GATT_REGISTER_OP_CHR 2
#define BLE_GATT_REGISTER_OP_DSC 3
struct ble_gatt_access_ctxt;
typedef int ble_gatt_access_fn(uint16_t conn_handle, uint16_t attr_handle,
                               struct ble_gatt_access_ctxt *ctxt, void *arg);
struct ble_gatt_dsc_def {
    const ble_uuid_t *uuid;
    uint8_t att_flags;
    uint8_t min_key_size;
    ble_gatt_access_fn *access_cb;
    void *arg;
};
struct ble_gatt_chr_def {
    const ble_uuid_t *uuid;
    ble_gatt_access_fn *access_cb;
    void *arg;
    struct ble_gatt_dsc_def *descriptors;
    ble_gatt_chr_flags flags;
    uint8_t min_key_size;
    uint16_t *val_handle;
    void *cpfd;
};
struct ble_gatt_svc_def {
    uint8_t type;
    const ble_uuid_t *uuid;
    const struct ble_gatt_svc_def **includes;
    const struct ble_gatt_chr_def *characteristics;
};
struct ble_gatt_access_ctxt {
    uint8_t op;
    struct os_mbuf *om;
    union { const struct ble_gatt_chr_def *chr; const struct ble_gatt_dsc_def *dsc; };
};
struct ble_gatt_register_ctxt { uint8_t op; };
int ble_gatts_count_cfg(const struct ble_gatt_svc_def *defs);
int ble_gatts_add_svcs(const struct ble_gatt_svc_def *defs);
int ble_gatts_notify_custom(uint16_t conn_handle, uint16_t att_handle, struct os_mbuf *om);
void ble_svc_gap_init(void);
void ble_svc_gatt_init(void);
int ble_svc_gap_device_name_set(const char *name);

/* ---- GAP ---------------------------------------------------------------- */
#define BLE_GAP_CONN_MODE_NON 0
#define BLE_GAP_CONN_MODE_DIR 1
#define BLE_GAP_CONN_MODE_UND 2
#define BLE_GAP_DISC_MODE_NON 0
#define BLE_GAP_DISC_MODE_LTD 1
#define BLE_GAP_DISC_MODE_GEN 2
#define BLE_HCI_ADV_FILT_NONE 0
#define BLE_HCI_ADV_FILT_SCAN 1
#define BLE_HCI_ADV_FILT_CONN 2
#define BLE_HCI_ADV_FILT_BOTH 3
#define BLE_GAP_ADV_ITVL_MS(t) ((t) * 1000 / 625)
#define BLE_HS_ADV_F_DISC_LTD 0x01
#define BLE_HS_ADV_F_DISC_GEN 0x02
#define BLE_HS_ADV_F_BREDR_UNSUP 0x04
#define BLE_GAP_EVENT_CONNECT 0
#define BLE_GAP_EVENT_DISCONNECT 1
#define BLE_GAP_EVENT_CONN_UPDATE 3
#define BLE_GAP_EVENT_ADV_COMPLETE 9
#define BLE_GAP_EVENT_ENC_CHANGE 10
#define BLE_GAP_EVENT_PASSKEY_ACTION 11
#define BLE_GAP_EVENT_SUBSCRIBE 14
#define BLE_GAP_SUBSCRIBE_REASON_WRITE 1
#define BLE_GAP_SUBSCRIBE_REASON_TERM 2
#define BLE_GAP_SUBSCRIBE_REASON_RESTORE 3
#define BLE_GAP_EVENT_MTU 15
#define BLE_GAP_EVENT_REPEAT_PAIRING 17
#define BLE_GAP_REPEAT_PAIRING_RETRY 1
#define BLE_GAP_REPEAT_PAIRING_IGNORE 2
#define BLE_SM_IOACT_NONE 0
#define BLE_SM_IOACT_OOB 1
#define BLE_SM_IOACT_INPUT 2
#define BLE_SM_IOACT_DISP 3
#define BLE_SM_IOACT_NUMCMP 4
#define BLE_SM_IO_CAP_DISP_ONLY 0x00
#define BLE_SM_IO_CAP_DISP_YES_NO 0x01
#define BLE_SM_IO_CAP_KEYBOARD_ONLY 0x02
#define BLE_SM_IO_CAP_NO_IO 0x03
#define BLE_SM_IO_CAP_KEYBOARD_DISP 0x04
#define BLE_SM_PAIR_KEY_DIST_ENC 0x01
#define BLE_SM_PAIR_KEY_DIST_ID 0x02
#define BLE_SM_PAIR_KEY_DIST_SIGN 0x04
struct ble_gap_sec_state {
    unsigned encrypted:1;
    unsigned authenticated:1;
    unsigned bonded:1;
    unsigned key_size:5;
};
struct ble_gap_conn_desc {
    struct ble_gap_sec_state sec_state;
    ble_addr_t our_id_addr, peer_id_addr, our_ota_addr, peer_ota_addr;
    uint16_t conn_handle, conn_itvl, conn_latency, supervision_timeout;
    uint8_t role, master_clock_accuracy;
};
struct ble_gap_passkey_params { uint8_t action; uint32_t numcmp; };
struct ble_gap_event {
    uint8_t type;
    union {
        struct { int status; uint16_t conn_handle; } connect;
        struct { int reason; struct ble_gap_conn_desc conn; } disconnect;
        struct { int reason; } adv_complete;
        struct { int status; uint16_t conn_handle; } conn_update;
        struct { int status; uint16_t conn_handle; } enc_change;
        struct { uint16_t conn_handle; struct ble_gap_passkey_params params; } passkey;
        struct {
            uint16_t conn_handle, attr_handle;
            uint8_t reason;
            uint8_t prev_notify:1, cur_notify:1, prev_indicate:1, cur_indicate:1;
        } subscribe;
        struct { uint16_t conn_handle, channel_id, value; } mtu;
        struct {
            uint16_t conn_handle;
            uint8_t cur_key_size, cur_authenticated:1, cur_sc:1;
            uint8_t new_key_size, new_authenticated:1, new_sc:1, new_bonding:1;
        } repeat_pairing;
    };
};
typedef int ble_gap_event_fn(struct ble_gap_event *event, void *arg);
struct ble_gap_adv_params {
    uint8_t conn_mode, disc_mode;
    uint16_t itvl_min, itvl_max;
    uint8_t channel_map, filter_policy;
    uint8_t high_duty_cycle:1;
};
struct ble_hs_adv_fields {
    uint8_t flags;
    const ble_uuid16_t *uuids16; uint8_t num_uuids16; unsigned uuids16_is_complete:1;
    const ble_uuid32_t *uuids32; uint8_t num_uuids32; unsigned uuids32_is_complete:1;
    const ble_uuid128_t *uuids128; uint8_t num_uuids128; unsigned uuids128_is_complete:1;
    const uint8_t *name; uint8_t name_len; unsigned name_is_complete:1;
    int8_t tx_pwr_lvl; unsigned tx_pwr_lvl_is_present:1;
    const uint8_t *slave_itvl_range;
    const uint8_t *svc_data_uuid16; uint8_t svc_data_uuid16_len;
    const uint8_t *public_tgt_addr; uint8_t num_public_tgt_addrs;
    uint16_t appearance; unsigned appearance_is_present:1;
    uint16_t adv_itvl; unsigned adv_itvl_is_present:1;
    const uint8_t *svc_data_uuid32; uint8_t svc_data_uuid32_len;
    const uint8_t *svc_data_uuid128; uint8_t svc_data_uuid128_len;
    const uint8_t *uri; uint8_t uri_len;
    const uint8_t *mfg_data; uint8_t mfg_data_len;
};
struct ble_sm_io { uint8_t action; union { uint32_t passkey; uint8_t oob[16]; uint8_t numcmp_accept; }; };
int ble_gap_adv_set_fields(const struct ble_hs_adv_fields *adv_fields);
int ble_gap_adv_rsp_set_fields(const struct ble_hs_adv_fields *rsp_fields);
int ble_gap_adv_start(uint8_t own_addr_type, const ble_addr_t *direct_addr, int32_t duration_ms,
                      const struct ble_gap_adv_params *adv_params, ble_gap_event_fn *cb, void *cb_arg);
int ble_gap_adv_stop(void);
int ble_gap_adv_active(void);
int ble_gap_terminate(uint16_t conn_handle, uint8_t hci_reason);
int ble_gap_conn_find(uint16_t handle, struct ble_gap_conn_desc *out_desc);
int ble_gap_wl_set(const ble_addr_t *addrs, uint8_t white_list_count);
int ble_gap_unpair(const ble_addr_t *peer_addr);
int ble_sm_inject_io(uint16_t conn_handle, struct ble_sm_io *pkey);

/* ---- identity ----------------------------------------------------------- */
int ble_hs_util_ensure_addr(int prefer_random);
int ble_hs_id_copy_addr(uint8_t id_addr_type, uint8_t *out_id_addr, int *out_is_nrpa);
int ble_hs_id_set_rnd(const uint8_t *rnd_addr);
int ble_hs_id_gen_rnd(int nrpa, ble_addr_t *out_addr);
uint8_t ble_hs_hci_get_hci_version(void);

/* ---- store (backed by Bluedroid's bond list) ---------------------------- */
#define BLE_STORE_OBJ_TYPE_OUR_SEC 1
#define BLE_STORE_OBJ_TYPE_PEER_SEC 2
#define BLE_STORE_OBJ_TYPE_CCCD 3
#define BLE_STORE_OBJ_TYPE_PEER_ADDR 4
struct ble_store_key_sec { ble_addr_t peer_addr; uint16_t ediv; uint64_t rand_num; unsigned ediv_rand_present:1; uint8_t idx; };
struct ble_store_value_sec {
    ble_addr_t peer_addr;
    uint8_t key_size; uint16_t ediv; uint64_t rand_num;
    uint8_t ltk[16]; uint8_t ltk_present:1;
    uint8_t irk[16]; uint8_t irk_present:1;
    uint8_t csrk[16]; uint8_t csrk_present:1;
    unsigned authenticated:1; uint8_t sc:1;
};
struct ble_store_key_rpa_rec { ble_addr_t peer_rpa_addr; uint8_t idx; };
struct ble_store_value_rpa_rec { ble_addr_t peer_rpa_addr; ble_addr_t peer_addr; };
union ble_store_key { struct ble_store_key_sec sec; struct ble_store_key_rpa_rec rpa_rec; };
union ble_store_value { struct ble_store_value_sec sec; struct ble_store_value_rpa_rec rpa_rec; };
struct ble_store_status_event { int event_code; };
typedef int ble_store_iterator_fn(int obj_type, union ble_store_value *val, void *cookie);
typedef int ble_store_status_fn(struct ble_store_status_event *event, void *arg);
int ble_store_iterate(int obj_type, ble_store_iterator_fn *callback, void *cookie);
int ble_store_delete(int obj_type, const union ble_store_key *key);
int ble_store_clear(void);
int ble_store_read_peer_sec(const struct ble_store_key_sec *key, struct ble_store_value_sec *value);
int ble_store_read_our_sec(const struct ble_store_key_sec *key, struct ble_store_value_sec *value);
int ble_store_util_bonded_peers(ble_addr_t *out_peer_id_addrs, int *out_num_peers, int max_peers);
int ble_store_util_delete_peer(const ble_addr_t *peer_id_addr);
int ble_store_util_status_rr(struct ble_store_status_event *event, void *arg);
void ble_store_config_init(void);

/* ---- host configuration ------------------------------------------------- */
typedef void ble_hs_reset_fn(int reason);
typedef void ble_hs_sync_fn(void);
typedef void ble_gatt_register_fn(struct ble_gatt_register_ctxt *ctxt, void *arg);
struct ble_hs_cfg {
    ble_hs_reset_fn *reset_cb;
    ble_hs_sync_fn *sync_cb;
    ble_gatt_register_fn *gatts_register_cb;
    void *gatts_register_arg;
    ble_store_status_fn *store_status_cb;
    void *store_status_arg;
    uint8_t sm_io_cap;
    unsigned sm_oob_data_flag:1;
    unsigned sm_bonding:1;
    unsigned sm_mitm:1;
    unsigned sm_sc:1;
    unsigned sm_keypress:1;
    uint8_t sm_our_key_dist;
    uint8_t sm_their_key_dist;
};
extern struct ble_hs_cfg ble_hs_cfg;

/* ---- all-in-one radio arbitration (bt_core.c) --------------------------- */
#include "bt_core.h"

#ifdef __cplusplus
}
#endif
