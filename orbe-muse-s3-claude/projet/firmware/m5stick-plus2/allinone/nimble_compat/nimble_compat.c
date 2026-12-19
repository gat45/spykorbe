// NimBLE host API on Bluedroid, for Muse's ble_server.c and muse_ble.c.
// See include/nimble_compat.h for the contract.
#include "nimble_compat.h"
#include <stdlib.h>
#include "esp_bt.h"
#include "esp_bt_main.h"
#include "esp_gap_ble_api.h"
#include "esp_gatts_api.h"
#include "esp_gatt_defs.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

static const char *TAG = "nimble_compat";
#define NC_APP_ID 0x4d55            /* "MU" */
#define NC_MAX_SVCS 8
#define NC_MAX_CHRS 24
#define NC_MAX_CONN 2
#define NC_PREP_MAX 600
#define NC_READ_CAP 520

struct ble_hs_cfg ble_hs_cfg;

/* ---- address helpers (NimBLE little-endian <-> Bluedroid big-endian) --- */
static void to_bd(const uint8_t le[6], esp_bd_addr_t bd) { for (int i = 0; i < 6; i++) bd[i] = le[5 - i]; }
static void from_bd(const esp_bd_addr_t bd, uint8_t le[6]) { for (int i = 0; i < 6; i++) le[i] = bd[5 - i]; }

int ble_uuid_cmp(const ble_uuid_t *a, const ble_uuid_t *b)
{
    if (a->type != b->type) return (int)a->type - (int)b->type;
    switch (a->type) {
    case BLE_UUID_TYPE_16: return (int)BLE_UUID16(a)->value - (int)BLE_UUID16(b)->value;
    case BLE_UUID_TYPE_32: return BLE_UUID32(a)->value == BLE_UUID32(b)->value ? 0 : 1;
    default: return memcmp(BLE_UUID128(a)->value, BLE_UUID128(b)->value, 16);
    }
}

/* ---- mbufs -------------------------------------------------------------- */
struct os_mbuf *nc_mbuf_alloc(uint16_t cap)
{
    struct os_mbuf *om = malloc(sizeof(*om) + cap);
    if (!om) return NULL;
    om->om_data = om->om_buf;
    om->om_len = 0;
    om->om_cap = cap;
    return om;
}

int os_mbuf_append(struct os_mbuf *om, const void *data, uint16_t len)
{
    if (!om) return BLE_HS_EINVAL;
    if ((uint32_t)om->om_len + len > om->om_cap) return BLE_HS_ENOMEM;
    memcpy(om->om_data + om->om_len, data, len);
    om->om_len += len;
    return 0;
}

int os_mbuf_copydata(const struct os_mbuf *om, int off, int len, void *dst)
{
    if (!om || off < 0 || len < 0 || off + len > om->om_len) return -1;
    memcpy(dst, om->om_data + off, len);
    return 0;
}

int os_mbuf_free_chain(struct os_mbuf *om) { free(om); return 0; }

struct os_mbuf *ble_hs_mbuf_from_flat(const void *buf, uint16_t len)
{
    struct os_mbuf *om = nc_mbuf_alloc(len);
    if (om && len) os_mbuf_append(om, buf, len);
    return om;
}

int ble_hs_mbuf_to_flat(const struct os_mbuf *om, void *flat, uint16_t max_len, uint16_t *out_copy_len)
{
    uint16_t n = om->om_len < max_len ? om->om_len : max_len;
    memcpy(flat, om->om_data, n);
    if (out_copy_len) *out_copy_len = n;
    return n < om->om_len ? BLE_HS_EMSGSIZE : 0;
}

/* ---- host task, queue, events ------------------------------------------- */
static struct ble_npl_eventq s_q;
static TaskHandle_t s_host;
static volatile bool s_stop;
static SemaphoreHandle_t s_stopped;
static struct ble_npl_event s_stop_ev;   /* sentinel */

struct ble_npl_eventq *nimble_port_get_dflt_eventq(void) { return &s_q; }

void ble_npl_event_init(struct ble_npl_event *ev, ble_npl_event_fn *fn, void *arg)
{
    ev->fn = fn;
    ev->arg = arg;
    ev->queued = false;
}
void ble_npl_event_deinit(struct ble_npl_event *ev) { ev->fn = NULL; }
void *ble_npl_event_get_arg(struct ble_npl_event *ev) { return ev->arg; }

void ble_npl_eventq_put(struct ble_npl_eventq *evq, struct ble_npl_event *ev)
{
    if (!evq->q || ev->queued) return;   /* NimBLE: an event is queued at most once */
    ev->queued = true;
    if (xQueueSend(evq->q, &ev, 0) != pdTRUE) {
        ev->queued = false;
        ESP_LOGE(TAG, "host queue full: event dropped");
    }
}

static void callout_fire(void *arg)
{
    struct ble_npl_callout *co = arg;
    ble_npl_eventq_put(co->evq, &co->ev);
}

void ble_npl_callout_init(struct ble_npl_callout *co, struct ble_npl_eventq *evq, ble_npl_event_fn *fn, void *arg)
{
    memset(co, 0, sizeof(*co));
    co->evq = evq;
    ble_npl_event_init(&co->ev, fn, arg);
    const esp_timer_create_args_t a = { .callback = callout_fire, .arg = co, .name = "nc_callout" };
    esp_timer_create(&a, (esp_timer_handle_t *)&co->timer);
}

int ble_npl_callout_reset(struct ble_npl_callout *co, ble_npl_time_t ticks)
{
    if (!co->timer) return BLE_HS_EINVAL;
    esp_timer_stop(co->timer);
    return esp_timer_start_once(co->timer, (uint64_t)(ticks ? ticks : 1) * 1000) == ESP_OK ? 0 : BLE_HS_EUNKNOWN;
}

void ble_npl_callout_stop(struct ble_npl_callout *co) { if (co->timer) esp_timer_stop(co->timer); }

/* A Bluedroid callback, copied to run on the host task. */
typedef struct {
    struct ble_npl_event ev;
    bool gatts;
    union { esp_gap_ble_cb_event_t gap; esp_gatts_cb_event_t gatts; } evt;
    esp_gatt_if_t gatts_if;
    union { esp_ble_gap_cb_param_t gap; esp_ble_gatts_cb_param_t gatts; } p;
    uint16_t handles[NC_MAX_CHRS * 3 + 1];   /* copy of add_attr_tab.handles */
    uint8_t data[];                           /* copy of write.value */
} nc_msg_t;

static void handle_msg(struct ble_npl_event *ev);

static void post_msg(nc_msg_t *m)
{
    ble_npl_event_init(&m->ev, handle_msg, m);
    if (!s_q.q || xQueueSend(s_q.q, &(struct ble_npl_event *){&m->ev}, pdMS_TO_TICKS(50)) != pdTRUE) {
        ESP_LOGE(TAG, "host queue full: Bluedroid event %d dropped", m->gatts ? (int)m->evt.gatts : (int)m->evt.gap);
        free(m);
    }
}

static void gap_cb(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *param)
{
    nc_msg_t *m = calloc(1, sizeof(*m));
    if (!m) return;
    m->gatts = false;
    m->evt.gap = event;
    m->p.gap = *param;
    post_msg(m);
}

static void gatts_cb(esp_gatts_cb_event_t event, esp_gatt_if_t gatts_if, esp_ble_gatts_cb_param_t *param)
{
    uint16_t extra = event == ESP_GATTS_WRITE_EVT ? param->write.len : 0;
    nc_msg_t *m = calloc(1, sizeof(*m) + extra);
    if (!m) {
        // Never leave a request without a response: the peer would time out.
        if (event == ESP_GATTS_WRITE_EVT && param->write.need_rsp)
            esp_ble_gatts_send_response(gatts_if, param->write.conn_id, param->write.trans_id, ESP_GATT_NO_RESOURCES, NULL);
        if (event == ESP_GATTS_READ_EVT && param->read.need_rsp)
            esp_ble_gatts_send_response(gatts_if, param->read.conn_id, param->read.trans_id, ESP_GATT_NO_RESOURCES, NULL);
        return;
    }
    m->gatts = true;
    m->evt.gatts = event;
    m->gatts_if = gatts_if;
    m->p.gatts = *param;
    if (extra) {
        memcpy(m->data, param->write.value, extra);
        m->p.gatts.write.value = m->data;
    }
    if (event == ESP_GATTS_CREAT_ATTR_TAB_EVT && param->add_attr_tab.handles) {
        uint16_t n = param->add_attr_tab.num_handle;
        if (n > sizeof(m->handles) / sizeof(m->handles[0])) n = sizeof(m->handles) / sizeof(m->handles[0]);
        memcpy(m->handles, param->add_attr_tab.handles, n * sizeof(uint16_t));
        m->p.gatts.add_attr_tab.handles = m->handles;
        m->p.gatts.add_attr_tab.num_handle = n;
    }
    post_msg(m);
}

void nimble_port_run(void)
{
    s_stop = false;
    struct ble_npl_event *ev;
    while (!s_stop) {
        if (xQueueReceive(s_q.q, &ev, portMAX_DELAY) != pdTRUE) continue;
        if (ev == &s_stop_ev) break;
        ev->queued = false;
        if (ev->fn) ev->fn(ev);
    }
    if (s_stopped) xSemaphoreGive(s_stopped);
}

int nimble_port_stop(void)
{
    if (!s_host) return 0;
    if (xTaskGetCurrentTaskHandle() == s_host) { s_stop = true; return 0; }
    struct ble_npl_event *ev = &s_stop_ev;
    if (xQueueSendToFront(s_q.q, &ev, pdMS_TO_TICKS(100)) != pdTRUE) return BLE_HS_EBUSY;
    return xSemaphoreTake(s_stopped, pdMS_TO_TICKS(2000)) == pdTRUE ? 0 : BLE_HS_ETIMEOUT;
}

static void host_entry(void *arg)
{
    ((TaskFunction_nc *)arg)(NULL);
}

/* ---- GATT table ----------------------------------------------------------- */
typedef struct {
    const struct ble_gatt_chr_def *chr;
    uint16_t val_handle, cccd_handle;
    uint8_t val_idx, cccd_idx;   /* attribute indexes in the service table */
} nc_chr_t;
typedef struct {
    const struct ble_gatt_svc_def *svc;
    esp_gatts_attr_db_t *db;
    uint8_t *props;
    uint16_t nattr;
    bool created;
} nc_svc_t;
static nc_svc_t s_svcs[NC_MAX_SVCS];
static unsigned s_nsvcs, s_created;
static nc_chr_t s_chrs[NC_MAX_CHRS];
static unsigned s_nchrs;
static esp_gatt_if_t s_if = ESP_GATT_IF_NONE;
static bool s_synced;

static const uint16_t UUID_PRI = ESP_GATT_UUID_PRI_SERVICE, UUID_SEC = ESP_GATT_UUID_SEC_SERVICE;
static const uint16_t UUID_CHR = ESP_GATT_UUID_CHAR_DECLARE, UUID_CCCD = ESP_GATT_UUID_CHAR_CLIENT_CONFIG;

int ble_gatts_count_cfg(const struct ble_gatt_svc_def *defs) { return defs ? 0 : BLE_HS_EINVAL; }

static uint16_t uuid_len(const ble_uuid_t *u) { return u->type == BLE_UUID_TYPE_16 ? 2 : u->type == BLE_UUID_TYPE_32 ? 4 : 16; }
static uint8_t *uuid_bytes(const ble_uuid_t *u)
{
    if (u->type == BLE_UUID_TYPE_16) return (uint8_t *)&BLE_UUID16(u)->value;
    if (u->type == BLE_UUID_TYPE_32) return (uint8_t *)&BLE_UUID32(u)->value;
    return BLE_UUID128(u)->value;   /* both stacks store 128-bit UUIDs little-endian */
}

static uint16_t perm_of(ble_gatt_chr_flags f)
{
    uint16_t p = 0;
    if (f & BLE_GATT_CHR_F_READ) {
        p |= f & BLE_GATT_CHR_F_READ_AUTHEN ? ESP_GATT_PERM_READ_ENC_MITM
           : f & BLE_GATT_CHR_F_READ_ENC ? ESP_GATT_PERM_READ_ENCRYPTED : ESP_GATT_PERM_READ;
    }
    if (f & (BLE_GATT_CHR_F_WRITE | BLE_GATT_CHR_F_WRITE_NO_RSP)) {
        p |= f & BLE_GATT_CHR_F_WRITE_AUTHEN ? ESP_GATT_PERM_WRITE_ENC_MITM
           : f & BLE_GATT_CHR_F_WRITE_ENC ? ESP_GATT_PERM_WRITE_ENCRYPTED : ESP_GATT_PERM_WRITE;
    }
    return p;
}

static uint8_t prop_of(ble_gatt_chr_flags f)
{
    uint8_t p = 0;
    if (f & BLE_GATT_CHR_F_READ) p |= ESP_GATT_CHAR_PROP_BIT_READ;
    if (f & BLE_GATT_CHR_F_WRITE_NO_RSP) p |= ESP_GATT_CHAR_PROP_BIT_WRITE_NR;
    if (f & BLE_GATT_CHR_F_WRITE) p |= ESP_GATT_CHAR_PROP_BIT_WRITE;
    if (f & BLE_GATT_CHR_F_NOTIFY) p |= ESP_GATT_CHAR_PROP_BIT_NOTIFY;
    if (f & BLE_GATT_CHR_F_INDICATE) p |= ESP_GATT_CHAR_PROP_BIT_INDICATE;
    return p;
}

int ble_gatts_add_svcs(const struct ble_gatt_svc_def *defs)
{
    if (!defs) return BLE_HS_EINVAL;
    for (; defs->type != BLE_GATT_SVC_TYPE_END; defs++) {
        if (s_nsvcs >= NC_MAX_SVCS) return BLE_HS_ENOMEM;
        unsigned nattr = 1, nchr = 0;
        for (const struct ble_gatt_chr_def *c = defs->characteristics; c && c->uuid; c++) {
            if (c->descriptors && c->descriptors->uuid) {
                ESP_LOGE(TAG, "characteristic descriptors are not supported");
                return BLE_HS_ENOTSUP;
            }
            nattr += 2 + ((c->flags & (BLE_GATT_CHR_F_NOTIFY | BLE_GATT_CHR_F_INDICATE)) ? 1 : 0);
            nchr++;
        }
        if (s_nchrs + nchr > NC_MAX_CHRS || nattr > NC_MAX_CHRS * 3 + 1) return BLE_HS_ENOMEM;
        nc_svc_t *s = &s_svcs[s_nsvcs];
        s->svc = defs;
        s->nattr = nattr;
        s->db = calloc(nattr, sizeof(*s->db));
        s->props = calloc(nchr ? nchr : 1, 1);
        if (!s->db || !s->props) { free(s->db); free(s->props); return BLE_HS_ENOMEM; }
        unsigned a = 0, k = 0;
        s->db[a++] = (esp_gatts_attr_db_t){
            {ESP_GATT_AUTO_RSP},
            {ESP_UUID_LEN_16, (uint8_t *)(defs->type == BLE_GATT_SVC_TYPE_SECONDARY ? &UUID_SEC : &UUID_PRI),
             ESP_GATT_PERM_READ, uuid_len(defs->uuid), uuid_len(defs->uuid), uuid_bytes(defs->uuid)}};
        for (const struct ble_gatt_chr_def *c = defs->characteristics; c && c->uuid; c++, k++) {
            s->props[k] = prop_of(c->flags);
            s->db[a++] = (esp_gatts_attr_db_t){{ESP_GATT_AUTO_RSP},
                {ESP_UUID_LEN_16, (uint8_t *)&UUID_CHR, ESP_GATT_PERM_READ, 1, 1, &s->props[k]}};
            nc_chr_t *x = &s_chrs[s_nchrs++];
            x->chr = c;
            x->val_idx = a;
            s->db[a++] = (esp_gatts_attr_db_t){{ESP_GATT_RSP_BY_APP},
                {uuid_len(c->uuid), uuid_bytes(c->uuid), perm_of(c->flags), ESP_GATT_MAX_ATTR_LEN, 0, NULL}};
            x->cccd_idx = 0;
            if (c->flags & (BLE_GATT_CHR_F_NOTIFY | BLE_GATT_CHR_F_INDICATE)) {
                x->cccd_idx = a;
                s->db[a++] = (esp_gatts_attr_db_t){{ESP_GATT_RSP_BY_APP},
                    {ESP_UUID_LEN_16, (uint8_t *)&UUID_CCCD, ESP_GATT_PERM_READ | ESP_GATT_PERM_WRITE, 2, 0, NULL}};
            }
        }
        s_nsvcs++;
    }
    return 0;
}

static nc_chr_t *chr_by_handle(uint16_t h, bool *is_cccd)
{
    for (unsigned i = 0; i < s_nchrs; i++) {
        if (s_chrs[i].val_handle == h) { *is_cccd = false; return &s_chrs[i]; }
        if (s_chrs[i].cccd_handle && s_chrs[i].cccd_handle == h) { *is_cccd = true; return &s_chrs[i]; }
    }
    return NULL;
}

/* ---- connections ---------------------------------------------------------- */
typedef struct {
    bool used;
    uint16_t id;
    esp_bd_addr_t bda;
    uint8_t addr_type;
    struct ble_gap_sec_state sec;
    uint16_t mtu;
    uint16_t cccd[NC_MAX_CHRS];
    uint16_t prep_handle, prep_len;
    uint8_t *prep;
    bool sec_pending;   /* a SEC_REQ waits for the passkey */
} nc_conn_t;
static nc_conn_t s_conn[NC_MAX_CONN];

static nc_conn_t *conn_by_id(uint16_t id)
{
    for (int i = 0; i < NC_MAX_CONN; i++) if (s_conn[i].used && s_conn[i].id == id) return &s_conn[i];
    return NULL;
}
static nc_conn_t *conn_by_bda(const esp_bd_addr_t bda)
{
    for (int i = 0; i < NC_MAX_CONN; i++) if (s_conn[i].used && !memcmp(s_conn[i].bda, bda, 6)) return &s_conn[i];
    return NULL;
}

static void fill_desc(const nc_conn_t *c, struct ble_gap_conn_desc *d)
{
    memset(d, 0, sizeof(*d));
    d->conn_handle = c->id;
    d->sec_state = c->sec;
    d->peer_id_addr.type = d->peer_ota_addr.type = c->addr_type;
    from_bd(c->bda, d->peer_id_addr.val);
    memcpy(d->peer_ota_addr.val, d->peer_id_addr.val, 6);
    d->role = 1;   /* slave */
    int dummy;
    ble_hs_id_copy_addr(BLE_ADDR_PUBLIC, d->our_id_addr.val, &dummy);
    d->our_ota_addr = d->our_id_addr;
}

int ble_gap_conn_find(uint16_t handle, struct ble_gap_conn_desc *out)
{
    nc_conn_t *c = conn_by_id(handle);
    if (!c) return BLE_HS_ENOTCONN;
    if (out) fill_desc(c, out);
    return 0;
}

int ble_gap_terminate(uint16_t conn_handle, uint8_t hci_reason)
{
    (void)hci_reason;   /* Bluedroid always sends 0x13 */
    nc_conn_t *c = conn_by_id(conn_handle);
    if (!c) return BLE_HS_ENOTCONN;
    return esp_ble_gap_disconnect(c->bda) == ESP_OK ? 0 : BLE_HS_EUNKNOWN;
}

/* ---- GAP: advertising ----------------------------------------------------- */
static ble_gap_event_fn *s_gap_cb;
static void *s_gap_arg;
static bool s_adv_on;
static esp_timer_handle_t s_adv_timer;
static struct ble_npl_event s_adv_done_ev;

static int emit(struct ble_gap_event *e) { return s_gap_cb ? s_gap_cb(e, s_gap_arg) : 0; }

static int put_field(uint8_t *out, int len, int max, uint8_t type, const void *data, uint8_t n)
{
    if (len + 2 + n > max) return -1;
    out[len] = n + 1;
    out[len + 1] = type;
    memcpy(out + len + 2, data, n);
    return len + 2 + n;
}

static int build_adv(const struct ble_hs_adv_fields *f, uint8_t out[31])
{
    int n = 0;
    if (f->flags && (n = put_field(out, n, 31, 0x01, &f->flags, 1)) < 0) return -1;
    if (f->num_uuids16) {
        uint8_t b[2 * 4];
        int k = f->num_uuids16 > 4 ? 4 : f->num_uuids16;
        for (int i = 0; i < k; i++) { b[2 * i] = f->uuids16[i].value; b[2 * i + 1] = f->uuids16[i].value >> 8; }
        if ((n = put_field(out, n, 31, f->uuids16_is_complete ? 0x03 : 0x02, b, 2 * k)) < 0) return -1;
    }
    if (f->num_uuids128 && f->uuids128 &&
        (n = put_field(out, n, 31, f->uuids128_is_complete ? 0x07 : 0x06, f->uuids128[0].value, 16)) < 0) return -1;
    if (f->name_len && (n = put_field(out, n, 31, f->name_is_complete ? 0x09 : 0x08, f->name, f->name_len)) < 0) return -1;
    if (f->tx_pwr_lvl_is_present && (n = put_field(out, n, 31, 0x0a, &f->tx_pwr_lvl, 1)) < 0) return -1;
    if (f->appearance_is_present) {
        uint8_t b[2] = { f->appearance, f->appearance >> 8 };
        if ((n = put_field(out, n, 31, 0x19, b, 2)) < 0) return -1;
    }
    if (f->mfg_data_len && (n = put_field(out, n, 31, 0xff, f->mfg_data, f->mfg_data_len)) < 0) return -1;
    return n;
}

int ble_gap_adv_set_fields(const struct ble_hs_adv_fields *f)
{
    uint8_t raw[31];
    int n = build_adv(f, raw);
    if (n < 0) return BLE_HS_EMSGSIZE;
    return esp_ble_gap_config_adv_data_raw(raw, n) == ESP_OK ? 0 : BLE_HS_EUNKNOWN;
}

int ble_gap_adv_rsp_set_fields(const struct ble_hs_adv_fields *f)
{
    uint8_t raw[31];
    int n = build_adv(f, raw);
    if (n < 0) return BLE_HS_EMSGSIZE;
    return esp_ble_gap_config_scan_rsp_data_raw(raw, n) == ESP_OK ? 0 : BLE_HS_EUNKNOWN;
}

static void adv_done(struct ble_npl_event *ev)
{
    (void)ev;
    if (!s_adv_on) return;
    s_adv_on = false;
    esp_ble_gap_stop_advertising();
    struct ble_gap_event e = { .type = BLE_GAP_EVENT_ADV_COMPLETE };
    e.adv_complete.reason = BLE_HS_ETIMEOUT;
    emit(&e);
}
static void adv_timer_cb(void *arg) { (void)arg; ble_npl_eventq_put(&s_q, &s_adv_done_ev); }

int ble_gap_adv_start(uint8_t own_addr_type, const ble_addr_t *direct_addr, int32_t duration_ms,
                      const struct ble_gap_adv_params *p, ble_gap_event_fn *cb, void *cb_arg)
{
    (void)direct_addr;
    if (!s_synced) return BLE_HS_ENOTSYNCED;
    if (s_adv_on) return BLE_HS_EALREADY;
    for (int i = 0; i < NC_MAX_CONN; i++) if (s_conn[i].used) return BLE_HS_EBUSY;   /* one peripheral link */
    esp_ble_adv_params_t a = {
        .adv_int_min = p->itvl_min ? p->itvl_min : 0x30,   /* NimBLE default 30-60 ms */
        .adv_int_max = p->itvl_max ? p->itvl_max : 0x60,
        .adv_type = p->conn_mode == BLE_GAP_CONN_MODE_NON ? ADV_TYPE_SCAN_IND : ADV_TYPE_IND,
        .own_addr_type = own_addr_type == BLE_OWN_ADDR_RANDOM ? BLE_ADDR_TYPE_RANDOM : BLE_ADDR_TYPE_PUBLIC,
        .channel_map = ADV_CHNL_ALL,
        .adv_filter_policy = p->filter_policy == BLE_HCI_ADV_FILT_CONN ? ADV_FILTER_ALLOW_SCAN_ANY_CON_WLST
                           : p->filter_policy == BLE_HCI_ADV_FILT_SCAN ? ADV_FILTER_ALLOW_SCAN_WLST_CON_ANY
                           : p->filter_policy == BLE_HCI_ADV_FILT_BOTH ? ADV_FILTER_ALLOW_SCAN_WLST_CON_WLST
                           : ADV_FILTER_ALLOW_SCAN_ANY_CON_ANY,
    };
    if (esp_ble_gap_start_advertising(&a) != ESP_OK) return BLE_HS_EUNKNOWN;
    s_gap_cb = cb;
    s_gap_arg = cb_arg;
    s_adv_on = true;
    if (duration_ms != BLE_HS_FOREVER && duration_ms > 0) {
        if (!s_adv_timer) {
            const esp_timer_create_args_t t = { .callback = adv_timer_cb, .name = "nc_adv" };
            esp_timer_create(&t, &s_adv_timer);
            ble_npl_event_init(&s_adv_done_ev, adv_done, NULL);
        }
        esp_timer_stop(s_adv_timer);
        esp_timer_start_once(s_adv_timer, (uint64_t)duration_ms * 1000);
    }
    return 0;
}

int ble_gap_adv_stop(void)
{
    if (s_adv_timer) esp_timer_stop(s_adv_timer);
    if (!s_adv_on) return BLE_HS_EALREADY;
    s_adv_on = false;
    return esp_ble_gap_stop_advertising() == ESP_OK ? 0 : BLE_HS_EUNKNOWN;
}

int ble_gap_adv_active(void) { return s_adv_on; }

int ble_gap_wl_set(const ble_addr_t *addrs, uint8_t count)
{
    if (esp_ble_gap_clear_whitelist() != ESP_OK) return BLE_HS_EUNKNOWN;
    for (uint8_t i = 0; i < count; i++) {
        esp_bd_addr_t bd;
        to_bd(addrs[i].val, bd);
        if (esp_ble_gap_update_whitelist(true, bd, addrs[i].type & 1 ? BLE_WL_ADDR_TYPE_RANDOM : BLE_WL_ADDR_TYPE_PUBLIC) != ESP_OK)
            return BLE_HS_EUNKNOWN;
    }
    return 0;
}

/* ---- identity ----------------------------------------------------------- */
int ble_hs_util_ensure_addr(int prefer_random) { (void)prefer_random; return 0; }

int ble_hs_id_copy_addr(uint8_t type, uint8_t *out, int *out_is_nrpa)
{
    if (out_is_nrpa) *out_is_nrpa = 0;
    if (type != BLE_ADDR_PUBLIC) return BLE_HS_ENOADDR;
    uint8_t mac[6];
    if (esp_read_mac(mac, ESP_MAC_BT) != ESP_OK) return BLE_HS_ENOADDR;
    if (out) from_bd(mac, out);
    return 0;
}

int ble_hs_id_set_rnd(const uint8_t *rnd)
{
    if ((rnd[5] & 0xc0) != 0xc0) return BLE_HS_EINVAL;   /* static random only */
    esp_bd_addr_t bd;
    to_bd(rnd, bd);
    return esp_ble_gap_set_rand_addr(bd) == ESP_OK ? 0 : BLE_HS_EUNKNOWN;
}

int ble_hs_id_gen_rnd(int nrpa, ble_addr_t *out)
{
    esp_fill_random(out->val, 6);
    out->type = BLE_ADDR_RANDOM;
    if (nrpa) out->val[5] &= 0x3f;
    else out->val[5] |= 0xc0;
    return 0;
}

uint8_t ble_hs_hci_get_hci_version(void) { return 0x08; }   /* ESP32: Bluetooth 4.2 LL */

int ble_svc_gap_device_name_set(const char *name)
{
    return esp_ble_gap_set_device_name(name) == ESP_OK ? 0 : BLE_HS_EUNKNOWN;
}
void ble_svc_gap_init(void) {}
void ble_svc_gatt_init(void) {}

/* ---- security --------------------------------------------------------------- */
static void apply_security(void)
{
    esp_ble_auth_req_t auth = 0;
    if (ble_hs_cfg.sm_bonding) auth |= ESP_LE_AUTH_BOND;
    if (ble_hs_cfg.sm_mitm) auth |= ESP_LE_AUTH_REQ_MITM;
    if (ble_hs_cfg.sm_sc) auth |= ESP_LE_AUTH_REQ_SC_ONLY;
    esp_ble_io_cap_t io = ble_hs_cfg.sm_io_cap;   /* same numbering as ESP_IO_CAP_* */
    uint8_t init_key = 0, rsp_key = 0, key_size = 16;
    if (ble_hs_cfg.sm_our_key_dist & BLE_SM_PAIR_KEY_DIST_ENC) rsp_key |= ESP_BLE_ENC_KEY_MASK;
    if (ble_hs_cfg.sm_our_key_dist & BLE_SM_PAIR_KEY_DIST_ID) rsp_key |= ESP_BLE_ID_KEY_MASK;
    if (ble_hs_cfg.sm_their_key_dist & BLE_SM_PAIR_KEY_DIST_ENC) init_key |= ESP_BLE_ENC_KEY_MASK;
    if (ble_hs_cfg.sm_their_key_dist & BLE_SM_PAIR_KEY_DIST_ID) init_key |= ESP_BLE_ID_KEY_MASK;
    esp_ble_gap_set_security_param(ESP_BLE_SM_AUTHEN_REQ_MODE, &auth, 1);
    esp_ble_gap_set_security_param(ESP_BLE_SM_IOCAP_MODE, &io, 1);
    esp_ble_gap_set_security_param(ESP_BLE_SM_MAX_KEY_SIZE, &key_size, 1);
    esp_ble_gap_set_security_param(ESP_BLE_SM_SET_INIT_KEY, &init_key, 1);
    esp_ble_gap_set_security_param(ESP_BLE_SM_SET_RSP_KEY, &rsp_key, 1);
}

// Muse draws the passkey (secure_random) on PASSKEY_ACTION and injects it.
// Bluedroid draws its own unless a static passkey is set before it replies to
// the pairing request: the shim asks Muse first (SEC_REQ), then sets it.
static bool s_injected;
int ble_sm_inject_io(uint16_t conn_handle, struct ble_sm_io *pkey)
{
    if (!conn_by_id(conn_handle)) return BLE_HS_ENOTCONN;
    if (pkey->action != BLE_SM_IOACT_DISP) return BLE_HS_ENOTSUP;
    uint32_t pk = pkey->passkey;
    if (pk > 999999) return BLE_HS_EINVAL;
    if (esp_ble_gap_set_security_param(ESP_BLE_SM_SET_STATIC_PASSKEY, &pk, sizeof(pk)) != ESP_OK) return BLE_HS_EUNKNOWN;
    s_injected = true;
    return 0;
}

/* ---- store ------------------------------------------------------------------ */
static int bonds(esp_ble_bond_dev_t **out)
{
    int n = esp_ble_get_bond_device_num();
    *out = NULL;
    if (n <= 0) return 0;
    *out = calloc(n, sizeof(**out));
    if (!*out) return -1;
    if (esp_ble_get_bond_device_list(&n, *out) != ESP_OK) { free(*out); *out = NULL; return -1; }
    return n;
}

static void bond_addr(const esp_ble_bond_dev_t *b, ble_addr_t *a)
{
    a->type = b->bd_addr_type == BLE_ADDR_TYPE_RANDOM || b->bd_addr_type == BLE_ADDR_TYPE_RPA_RANDOM ? BLE_ADDR_RANDOM : BLE_ADDR_PUBLIC;
    from_bd(b->bd_addr, a->val);
}

static int find_bond(const ble_addr_t *peer, struct ble_store_value_sec *v)
{
    esp_ble_bond_dev_t *list;
    int n = bonds(&list), rc = BLE_HS_ENOENT;
    for (int i = 0; i < n; i++) {
        ble_addr_t a;
        bond_addr(&list[i], &a);
        if (memcmp(a.val, peer->val, 6)) continue;
        if (v) {
            memset(v, 0, sizeof(*v));
            v->peer_addr = a;
            v->key_size = list[i].bond_key.penc_key.key_size;
            v->ltk_present = (list[i].bond_key.key_mask & ESP_BLE_ENC_KEY_MASK) != 0;
            v->irk_present = (list[i].bond_key.key_mask & ESP_BLE_ID_KEY_MASK) != 0;
            v->authenticated = (list[i].bond_key.penc_key.sec_level >= 4);   /* BTM_SEC_AUTHENTICATED level */
            v->sc = 1;   /* Muse pairs with SC only (sm_sc=1, AUTH_REQ_SC_ONLY) */
        }
        rc = 0;
        break;
    }
    if (list) { memset(list, 0, n * sizeof(*list)); free(list); }
    return rc;
}

int ble_store_read_peer_sec(const struct ble_store_key_sec *key, struct ble_store_value_sec *value) { return find_bond(&key->peer_addr, value); }
int ble_store_read_our_sec(const struct ble_store_key_sec *key, struct ble_store_value_sec *value) { return find_bond(&key->peer_addr, value); }

static int remove_bond(const ble_addr_t *a)
{
    if (find_bond(a, NULL) != 0) return BLE_HS_ENOENT;
    esp_bd_addr_t bd;
    to_bd(a->val, bd);
    return esp_ble_remove_bond_device(bd) == ESP_OK ? 0 : BLE_HS_ESTORE_FAIL;
}

int ble_gap_unpair(const ble_addr_t *peer) { return remove_bond(peer); }
int ble_store_util_delete_peer(const ble_addr_t *peer) { return remove_bond(peer); }

int ble_store_delete(int obj_type, const union ble_store_key *key)
{
    if (obj_type == BLE_STORE_OBJ_TYPE_PEER_ADDR) return remove_bond(&key->rpa_rec.peer_rpa_addr);
    if (obj_type == BLE_STORE_OBJ_TYPE_OUR_SEC || obj_type == BLE_STORE_OBJ_TYPE_PEER_SEC) return remove_bond(&key->sec.peer_addr);
    return BLE_HS_ENOTSUP;
}

int ble_store_clear(void)
{
    esp_ble_bond_dev_t *list;
    int n = bonds(&list), rc = n < 0 ? BLE_HS_ESTORE_FAIL : 0;
    for (int i = 0; i < n; i++)
        if (esp_ble_remove_bond_device(list[i].bd_addr) != ESP_OK) rc = BLE_HS_ESTORE_FAIL;
    if (list) { memset(list, 0, n * sizeof(*list)); free(list); }
    return rc;
}

int ble_store_iterate(int obj_type, ble_store_iterator_fn *cb, void *cookie)
{
    esp_ble_bond_dev_t *list;
    int n = bonds(&list);
    if (n < 0) return BLE_HS_ESTORE_FAIL;
    int rc = 0;
    for (int i = 0; i < n && rc == 0; i++) {
        union ble_store_value v;
        memset(&v, 0, sizeof(v));
        ble_addr_t a;
        bond_addr(&list[i], &a);
        if (obj_type == BLE_STORE_OBJ_TYPE_PEER_ADDR) { v.rpa_rec.peer_rpa_addr = a; v.rpa_rec.peer_addr = a; }
        else v.sec.peer_addr = a;
        rc = cb(obj_type, &v, cookie);
    }
    if (list) { memset(list, 0, n * sizeof(*list)); free(list); }
    return 0;
}

int ble_store_util_bonded_peers(ble_addr_t *out, int *num, int max)
{
    esp_ble_bond_dev_t *list;
    int n = bonds(&list);
    if (n < 0) return BLE_HS_ESTORE_FAIL;
    *num = 0;
    for (int i = 0; i < n && *num < max; i++) bond_addr(&list[i], &out[(*num)++]);
    if (list) { memset(list, 0, n * sizeof(*list)); free(list); }
    return 0;
}

int ble_store_util_status_rr(struct ble_store_status_event *event, void *arg) { (void)event; (void)arg; return 0; }
void ble_store_config_init(void) {}   /* Bluedroid persists bonds itself (bt_config in NVS) */

/* ---- GATT runtime ------------------------------------------------------------ */
static int access(nc_chr_t *x, uint16_t conn, uint8_t op, struct os_mbuf *om)
{
    struct ble_gatt_access_ctxt ctxt = { .op = op, .om = om, .chr = x->chr };
    return x->chr->access_cb ? x->chr->access_cb(conn, x->val_handle, &ctxt, x->chr->arg) : BLE_ATT_ERR_UNLIKELY;
}

static void respond(uint16_t conn, uint32_t trans, int att_rc, uint16_t handle, const uint8_t *val, uint16_t len, uint16_t offset)
{
    esp_gatt_rsp_t *rsp = calloc(1, sizeof(*rsp));
    if (!rsp) { esp_ble_gatts_send_response(s_if, conn, trans, ESP_GATT_NO_RESOURCES, NULL); return; }
    rsp->attr_value.handle = handle;
    rsp->attr_value.offset = offset;
    if (val && len > offset) {
        rsp->attr_value.len = len - offset > ESP_GATT_MAX_ATTR_LEN ? ESP_GATT_MAX_ATTR_LEN : len - offset;
        memcpy(rsp->attr_value.value, val + offset, rsp->attr_value.len);
    }
    esp_ble_gatts_send_response(s_if, conn, trans, att_rc ? (esp_gatt_status_t)att_rc : ESP_GATT_OK, rsp);
    free(rsp);
}

static void subscribe(nc_conn_t *c, nc_chr_t *x, uint16_t v)
{
    unsigned i = x - s_chrs;
    uint16_t prev = c->cccd[i];
    c->cccd[i] = v;
    struct ble_gap_event e = { .type = BLE_GAP_EVENT_SUBSCRIBE };
    e.subscribe.conn_handle = c->id;
    e.subscribe.attr_handle = x->val_handle;
    e.subscribe.reason = BLE_GAP_SUBSCRIBE_REASON_WRITE;
    e.subscribe.prev_notify = prev & 1;
    e.subscribe.cur_notify = v & 1;
    e.subscribe.prev_indicate = (prev >> 1) & 1;
    e.subscribe.cur_indicate = (v >> 1) & 1;
    emit(&e);
}

static void write_value(nc_conn_t *c, nc_chr_t *x, bool cccd, const uint8_t *val, uint16_t len, int *rc)
{
    if (cccd) {
        if (len != 2) { *rc = BLE_ATT_ERR_INVALID_ATTR_VALUE_LEN; return; }
        subscribe(c, x, val[0] | val[1] << 8);
        *rc = 0;
        return;
    }
    struct os_mbuf *om = ble_hs_mbuf_from_flat(val, len);
    if (!om) { *rc = BLE_ATT_ERR_INSUFFICIENT_RES; return; }
    *rc = access(x, c->id, BLE_GATT_ACCESS_OP_WRITE_CHR, om);
    os_mbuf_free_chain(om);
}

int ble_gatts_notify_custom(uint16_t conn_handle, uint16_t att_handle, struct os_mbuf *om)
{
    int rc = BLE_HS_ENOTCONN;
    nc_conn_t *c = conn_by_id(conn_handle);
    if (c && s_if != ESP_GATT_IF_NONE) {
        rc = esp_ble_gatts_send_indicate(s_if, conn_handle, att_handle, om->om_len, om->om_data, false) == ESP_OK ? 0 : BLE_HS_ENOMEM;
    }
    os_mbuf_free_chain(om);   /* NimBLE consumes the mbuf in every case */
    return rc;
}

/* ---- Bluedroid events, on the host task ------------------------------------------ */
static void table_ready(void)
{
    apply_security();
    s_synced = true;
    ESP_LOGI(TAG, "GATT table up: %u services, %u characteristics", s_nsvcs, s_nchrs);
    if (ble_hs_cfg.sync_cb) ble_hs_cfg.sync_cb();
}

static void on_gatts(nc_msg_t *m)
{
    esp_ble_gatts_cb_param_t *p = &m->p.gatts;
    switch (m->evt.gatts) {
    case ESP_GATTS_REG_EVT:
        if (p->reg.status != ESP_GATT_OK || p->reg.app_id != NC_APP_ID) break;
        s_if = m->gatts_if;
        s_created = 0;
        for (unsigned i = 0; i < s_nsvcs; i++)
            esp_ble_gatts_create_attr_tab(s_svcs[i].db, s_if, s_svcs[i].nattr, i);
        if (!s_nsvcs) table_ready();
        break;
    case ESP_GATTS_CREAT_ATTR_TAB_EVT: {
        unsigned i = p->add_attr_tab.svc_inst_id;
        if (i >= s_nsvcs || p->add_attr_tab.status != ESP_GATT_OK || p->add_attr_tab.num_handle != s_svcs[i].nattr) {
            ESP_LOGE(TAG, "service %u table refused (status 0x%x)", i, p->add_attr_tab.status);
            break;   // never synced: ble_server holds advertising without the whole table
        }
        nc_svc_t *s = &s_svcs[i];
        for (unsigned k = 0; k < s_nchrs; k++) {
            const struct ble_gatt_chr_def *c = s_chrs[k].chr;
            bool mine = false;
            for (const struct ble_gatt_chr_def *d = s->svc->characteristics; d && d->uuid; d++) if (d == c) mine = true;
            if (!mine) continue;
            s_chrs[k].val_handle = p->add_attr_tab.handles[s_chrs[k].val_idx];
            s_chrs[k].cccd_handle = s_chrs[k].cccd_idx ? p->add_attr_tab.handles[s_chrs[k].cccd_idx] : 0;
            if (c->val_handle) *c->val_handle = s_chrs[k].val_handle;
        }
        esp_ble_gatts_start_service(p->add_attr_tab.handles[0]);
        s->created = true;
        if (++s_created == s_nsvcs) table_ready();
        break;
    }
    case ESP_GATTS_CONNECT_EVT: {
        nc_conn_t *c = NULL;
        for (int i = 0; i < NC_MAX_CONN && !c; i++) if (!s_conn[i].used) c = &s_conn[i];
        if (!c) { esp_ble_gap_disconnect(p->connect.remote_bda); break; }
        memset(c, 0, sizeof(*c));
        c->used = true;
        c->id = p->connect.conn_id;
        memcpy(c->bda, p->connect.remote_bda, 6);
        c->addr_type = p->connect.ble_addr_type == BLE_ADDR_TYPE_PUBLIC ? BLE_ADDR_PUBLIC : BLE_ADDR_RANDOM;
        c->mtu = 23;
        s_adv_on = false;   /* a connection ends undirected advertising */
        if (s_adv_timer) esp_timer_stop(s_adv_timer);
        struct ble_gap_event e = { .type = BLE_GAP_EVENT_CONNECT };
        e.connect.status = 0;
        e.connect.conn_handle = c->id;
        emit(&e);
        break;
    }
    case ESP_GATTS_DISCONNECT_EVT: {
        nc_conn_t *c = conn_by_id(p->disconnect.conn_id);
        if (!c) break;
        struct ble_gap_event e = { .type = BLE_GAP_EVENT_DISCONNECT };
        e.disconnect.reason = BLE_HS_HCI_ERR(p->disconnect.reason);
        fill_desc(c, &e.disconnect.conn);
        free(c->prep);
        memset(c, 0, sizeof(*c));
        emit(&e);
        break;
    }
    case ESP_GATTS_MTU_EVT: {
        nc_conn_t *c = conn_by_id(p->mtu.conn_id);
        if (!c) break;
        c->mtu = p->mtu.mtu;
        struct ble_gap_event e = { .type = BLE_GAP_EVENT_MTU };
        e.mtu.conn_handle = c->id;
        e.mtu.channel_id = 4;
        e.mtu.value = p->mtu.mtu;
        emit(&e);
        break;
    }
    case ESP_GATTS_READ_EVT: {
        bool cccd;
        nc_chr_t *x = chr_by_handle(p->read.handle, &cccd);
        nc_conn_t *c = conn_by_id(p->read.conn_id);
        if (!p->read.need_rsp) break;
        if (!x || !c) { respond(p->read.conn_id, p->read.trans_id, BLE_ATT_ERR_INVALID_HANDLE, p->read.handle, NULL, 0, 0); break; }
        if (cccd) {
            uint16_t v = c->cccd[x - s_chrs];
            uint8_t b[2] = { v, v >> 8 };
            respond(c->id, p->read.trans_id, p->read.offset > 2 ? BLE_ATT_ERR_INVALID_OFFSET : 0, p->read.handle, b, 2, p->read.offset);
            break;
        }
        struct os_mbuf *om = nc_mbuf_alloc(NC_READ_CAP);
        int rc = om ? access(x, c->id, BLE_GATT_ACCESS_OP_READ_CHR, om) : BLE_ATT_ERR_INSUFFICIENT_RES;
        if (!rc && p->read.offset > om->om_len) rc = BLE_ATT_ERR_INVALID_OFFSET;
        respond(c->id, p->read.trans_id, rc, p->read.handle, om ? om->om_data : NULL, om ? om->om_len : 0, p->read.offset);
        free(om);
        break;
    }
    case ESP_GATTS_WRITE_EVT: {
        bool cccd;
        nc_chr_t *x = chr_by_handle(p->write.handle, &cccd);
        nc_conn_t *c = conn_by_id(p->write.conn_id);
        int rc = 0;
        if (!x || !c) rc = BLE_ATT_ERR_INVALID_HANDLE;
        else if (p->write.is_prep) {
            // Long write: queue until EXECUTE, echo the part back (ATT Prepare Write Response).
            if (cccd || (c->prep && c->prep_handle != p->write.handle)) rc = BLE_ATT_ERR_UNLIKELY;
            else if ((uint32_t)p->write.offset + p->write.len > NC_PREP_MAX) rc = BLE_ATT_ERR_PREPARE_QUEUE_FULL;
            else if (!c->prep && !(c->prep = malloc(NC_PREP_MAX))) rc = BLE_ATT_ERR_INSUFFICIENT_RES;
            else if (p->write.offset != c->prep_len) rc = BLE_ATT_ERR_INVALID_OFFSET;
            else {
                c->prep_handle = p->write.handle;
                memcpy(c->prep + p->write.offset, p->write.value, p->write.len);
                c->prep_len = p->write.offset + p->write.len;
            }
            if (p->write.need_rsp) {
                esp_gatt_rsp_t *rsp = calloc(1, sizeof(*rsp));
                if (rsp) {
                    rsp->attr_value.handle = p->write.handle;
                    rsp->attr_value.offset = p->write.offset;
                    rsp->attr_value.len = p->write.len;
                    memcpy(rsp->attr_value.value, p->write.value, p->write.len);
                }
                esp_ble_gatts_send_response(s_if, p->write.conn_id, p->write.trans_id,
                                            rc ? (esp_gatt_status_t)rc : ESP_GATT_OK, rsp);
                free(rsp);
            }
            if (rc && c) { free(c->prep); c->prep = NULL; c->prep_len = 0; }
            break;
        } else if (p->write.offset) rc = BLE_ATT_ERR_ATTR_NOT_LONG;
        else write_value(c, x, cccd, p->write.value, p->write.len, &rc);
        if (p->write.need_rsp) respond(p->write.conn_id, p->write.trans_id, rc, p->write.handle, NULL, 0, 0);
        break;
    }
    case ESP_GATTS_EXEC_WRITE_EVT: {
        nc_conn_t *c = conn_by_id(p->exec_write.conn_id);
        int rc = 0;
        if (c && c->prep && p->exec_write.exec_write_flag == ESP_GATT_PREP_WRITE_EXEC) {
            bool cccd;
            nc_chr_t *x = chr_by_handle(c->prep_handle, &cccd);
            if (x) write_value(c, x, cccd, c->prep, c->prep_len, &rc);
        }
        if (c) { free(c->prep); c->prep = NULL; c->prep_len = 0; }
        esp_ble_gatts_send_response(s_if, p->exec_write.conn_id, p->exec_write.trans_id,
                                    rc ? (esp_gatt_status_t)rc : ESP_GATT_OK, NULL);
        break;
    }
    default:
        break;
    }
}

static void on_gap(nc_msg_t *m)
{
    esp_ble_gap_cb_param_t *p = &m->p.gap;
    switch (m->evt.gap) {
    case ESP_GAP_BLE_ADV_START_COMPLETE_EVT:
        if (p->adv_start_cmpl.status != ESP_BT_STATUS_SUCCESS) {
            ESP_LOGW(TAG, "advertising refused by the controller (status %d)", p->adv_start_cmpl.status);
            s_adv_on = false;
            struct ble_gap_event e = { .type = BLE_GAP_EVENT_ADV_COMPLETE };
            e.adv_complete.reason = BLE_HS_ECONTROLLER;
            emit(&e);
        }
        break;
    case ESP_GAP_BLE_SEC_REQ_EVT: {
        nc_conn_t *c = conn_by_bda(p->ble_security.ble_req.bd_addr);
        if (!c) { esp_ble_gap_security_rsp(p->ble_security.ble_req.bd_addr, false); break; }
        // Muse shows its own passkey: ask it first, then accept with that passkey.
        s_injected = false;
        struct ble_gap_event e = { .type = BLE_GAP_EVENT_PASSKEY_ACTION };
        e.passkey.conn_handle = c->id;
        e.passkey.params.action = ble_hs_cfg.sm_io_cap == BLE_SM_IO_CAP_NO_IO ? BLE_SM_IOACT_NONE : BLE_SM_IOACT_DISP;
        if (e.passkey.params.action == BLE_SM_IOACT_DISP) emit(&e);
        bool accept = e.passkey.params.action != BLE_SM_IOACT_DISP || s_injected;
        esp_ble_gap_security_rsp(p->ble_security.ble_req.bd_addr, accept && conn_by_bda(p->ble_security.ble_req.bd_addr));
        break;
    }
    case ESP_GAP_BLE_PASSKEY_NOTIF_EVT:
        ESP_LOGI(TAG, "pairing: passkey %s", s_injected ? "from Muse" : "from Bluedroid (not shown by Muse)");
        break;
    case ESP_GAP_BLE_NC_REQ_EVT:
        // DisplayOnly never does numeric comparison: refuse it, as NimBLE would.
        esp_ble_confirm_reply(p->ble_security.key_notif.bd_addr, false);
        break;
    case ESP_GAP_BLE_AUTH_CMPL_EVT: {
        const esp_ble_auth_cmpl_t *a = &p->ble_security.auth_cmpl;
        uint32_t none = 0;
        esp_ble_gap_set_security_param(ESP_BLE_SM_CLEAR_STATIC_PASSKEY, &none, sizeof(none));
        s_injected = false;
        nc_conn_t *c = conn_by_bda(a->bd_addr);
        if (!c) break;
        if (a->success) {
            c->sec.encrypted = 1;
            c->sec.authenticated = (a->auth_mode & ESP_LE_AUTH_REQ_MITM) != 0;
            c->sec.bonded = (a->auth_mode & ESP_LE_AUTH_BOND) != 0;
            c->sec.key_size = 16;
        }
        struct ble_gap_event e = { .type = BLE_GAP_EVENT_ENC_CHANGE };
        e.enc_change.conn_handle = c->id;
        e.enc_change.status = a->success ? 0 : BLE_HS_ERR_SM_US_BASE + (a->fail_reason & 0xff);
        emit(&e);
        break;
    }
    default:
        break;
    }
}

static void handle_msg(struct ble_npl_event *ev)
{
    nc_msg_t *m = ev->arg;
    if (m->gatts) on_gatts(m);
    else on_gap(m);
    free(m);
}

/* ---- port lifetime -------------------------------------------------------------- */
esp_err_t nimble_port_init(void)
{
    esp_err_t e = bt_core_acquire(BT_CORE_BLE);
    if (e != ESP_OK) return e;
    if (!s_q.q) s_q.q = xQueueCreate(32, sizeof(struct ble_npl_event *));
    if (!s_stopped) s_stopped = xSemaphoreCreateBinary();
    if (!s_q.q || !s_stopped) { bt_core_release(BT_CORE_BLE); return ESP_ERR_NO_MEM; }
    xQueueReset(s_q.q);
    xSemaphoreTake(s_stopped, 0);   /* a stop from the host task itself left it given */
    s_nsvcs = s_nchrs = s_created = 0;
    s_synced = false;
    s_adv_on = false;
    memset(s_conn, 0, sizeof(s_conn));
    if ((e = esp_ble_gap_register_callback(gap_cb)) != ESP_OK ||
        (e = esp_ble_gatts_register_callback(gatts_cb)) != ESP_OK) {
        bt_core_release(BT_CORE_BLE);
        return e;
    }
    return ESP_OK;
}

void nimble_port_freertos_init(TaskFunction_nc *fn)
{
    // Registering the app starts the table creation; sync_cb follows on the host task.
    if (xTaskCreatePinnedToCore(host_entry, "nimble_host", 4096 + 1024, (void *)fn, 21, &s_host, 0) != pdPASS) {
        ESP_LOGE(TAG, "host task unavailable");
        return;
    }
    esp_ble_gatts_app_register(NC_APP_ID);
}

void nimble_port_freertos_deinit(void)
{
    TaskHandle_t me = s_host;
    s_host = NULL;
    if (me == xTaskGetCurrentTaskHandle()) vTaskDelete(NULL);
}

esp_err_t nimble_port_deinit(void)
{
    if (s_adv_on) ble_gap_adv_stop();
    if (s_if != ESP_GATT_IF_NONE) esp_ble_gatts_app_unregister(s_if);
    s_if = ESP_GATT_IF_NONE;
    s_synced = false;
    for (unsigned i = 0; i < s_nsvcs; i++) { free(s_svcs[i].db); free(s_svcs[i].props); }
    memset(s_svcs, 0, sizeof(s_svcs));
    memset(s_chrs, 0, sizeof(s_chrs));
    for (int i = 0; i < NC_MAX_CONN; i++) free(s_conn[i].prep);
    memset(s_conn, 0, sizeof(s_conn));
    s_nsvcs = s_nchrs = 0;
    bt_core_release(BT_CORE_BLE);
    return ESP_OK;
}
