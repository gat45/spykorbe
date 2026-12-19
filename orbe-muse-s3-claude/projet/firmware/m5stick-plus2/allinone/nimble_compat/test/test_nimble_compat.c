// Host test of nimble_compat on mocked Bluedroid, built against the real
// ESP-IDF v6.0.3 Bluedroid headers (allinone/idf-ref), so field names are checked.
// The scenario follows Muse's ble_server.c / muse_ble.c usage.
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "nimble_compat.h"
#include "esp_bt.h"
#include "esp_bt_main.h"
#include "esp_gap_ble_api.h"
#include "esp_gatts_api.h"
#include "esp_mac.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

static int failures;
#define CHECK(c) do { if (!(c)) { printf("  FAIL %s (line %d)\n", #c, __LINE__); failures++; } } while (0)

/* ---- FreeRTOS mocks (single thread) ---------------------------------------- */
struct mock_queue { unsigned len, item, n, head; uint8_t *buf; };
QueueHandle_t xQueueCreate(unsigned len, unsigned item)
{
    struct mock_queue *q = calloc(1, sizeof(*q));
    q->len = len; q->item = item; q->buf = calloc(len, item);
    return q;
}
BaseType_t xQueueSend(QueueHandle_t q, const void *it, TickType_t w)
{
    (void)w;
    if (q->n == q->len) return pdFALSE;
    memcpy(q->buf + ((q->head + q->n) % q->len) * q->item, it, q->item);
    q->n++;
    return pdTRUE;
}
BaseType_t xQueueSendToFront(QueueHandle_t q, const void *it, TickType_t w)
{
    (void)w;
    if (q->n == q->len) return pdFALSE;
    q->head = (q->head + q->len - 1) % q->len;
    memcpy(q->buf + q->head * q->item, it, q->item);
    q->n++;
    return pdTRUE;
}
BaseType_t xQueueReceive(QueueHandle_t q, void *it, TickType_t w)
{
    (void)w;
    if (!q->n) return pdFALSE;
    memcpy(it, q->buf + q->head * q->item, q->item);
    q->head = (q->head + 1) % q->len;
    q->n--;
    return pdTRUE;
}
BaseType_t xQueueReset(QueueHandle_t q) { q->n = q->head = 0; return pdTRUE; }
struct mock_sem { int count; };
SemaphoreHandle_t xSemaphoreCreateBinary(void) { return calloc(1, sizeof(struct mock_sem)); }
SemaphoreHandle_t xSemaphoreCreateMutexStatic(StaticSemaphore_t *b) { (void)b; struct mock_sem *s = calloc(1, sizeof(*s)); s->count = 1; return s; }
BaseType_t xSemaphoreTake(SemaphoreHandle_t s, TickType_t w) { (void)w; if (!s->count) return pdFALSE; s->count--; return pdTRUE; }
BaseType_t xSemaphoreGive(SemaphoreHandle_t s) { s->count = 1; return pdTRUE; }
static struct mock_task { int id; } host_task_obj = {1}, test_task_obj = {2};
static TaskHandle_t current = &test_task_obj;
static TaskFunction_t host_fn;
BaseType_t xTaskCreatePinnedToCore(TaskFunction_t fn, const char *n, uint32_t s, void *arg, unsigned p, TaskHandle_t *out, int c)
{
    (void)n; (void)s; (void)p; (void)c; host_fn = (TaskFunction_t)arg; (void)fn;
    *out = &host_task_obj;
    return pdPASS;
}
TaskHandle_t xTaskGetCurrentTaskHandle(void) { return current; }
void vTaskDelete(TaskHandle_t t) { (void)t; }

/* Run the host task's loop body until the queue is empty. */
static void pump(void)
{
    struct mock_queue *q = nimble_port_get_dflt_eventq()->q;
    struct ble_npl_event *ev;
    current = &host_task_obj;
    while (xQueueReceive(q, &ev, 0)) { ev->queued = false; if (ev->fn) ev->fn(ev); }
    current = &test_task_obj;
}

/* ---- timers --------------------------------------------------------------------- */
struct mock_timer { esp_timer_cb_t cb; void *arg; int64_t due; bool armed; };
static struct mock_timer *timers[16];
static int ntimers;
static int64_t now_us;
esp_err_t esp_timer_create(const esp_timer_create_args_t *a, esp_timer_handle_t *out)
{
    struct mock_timer *t = calloc(1, sizeof(*t));
    t->cb = a->callback; t->arg = a->arg;
    timers[ntimers++] = t;
    *out = t;
    return ESP_OK;
}
esp_err_t esp_timer_start_once(esp_timer_handle_t t, uint64_t us) { t->due = now_us + us; t->armed = true; return ESP_OK; }
esp_err_t esp_timer_stop(esp_timer_handle_t t) { t->armed = false; return ESP_OK; }
int64_t esp_timer_get_time(void) { return now_us; }
static void advance(int64_t us)
{
    now_us += us;
    for (int i = 0; i < ntimers; i++)
        if (timers[i]->armed && timers[i]->due <= now_us) { timers[i]->armed = false; timers[i]->cb(timers[i]->arg); }
    pump();
}

/* ---- controller / Bluedroid mocks ------------------------------------------------ */
static int ctrl_mode, ctrl_inited, ble_mem_released, bluedroid_on;
esp_err_t esp_bt_controller_mem_release(esp_bt_mode_t m) { if (ctrl_inited) return ESP_ERR_INVALID_STATE; if (m == ESP_BT_MODE_BLE) ble_mem_released = 1; return ESP_OK; }
esp_err_t esp_bt_controller_init(esp_bt_controller_config_t *c) { (void)c; ctrl_inited = 1; return ESP_OK; }
esp_err_t esp_bt_controller_deinit(void) { ctrl_inited = 0; return ESP_OK; }
esp_err_t esp_bt_controller_enable(esp_bt_mode_t m)
{
    if ((m & ESP_BT_MODE_BLE) && ble_mem_released) return ESP_ERR_INVALID_STATE;
    ctrl_mode = m;
    return ESP_OK;
}
esp_err_t esp_bt_controller_disable(void) { ctrl_mode = 0; return ESP_OK; }
esp_err_t esp_bluedroid_init_with_cfg(esp_bluedroid_config_t *c) { (void)c; return ESP_OK; }
esp_err_t esp_bluedroid_deinit(void) { return ESP_OK; }
esp_err_t esp_bluedroid_enable(void) { bluedroid_on = 1; return ESP_OK; }
esp_err_t esp_bluedroid_disable(void) { bluedroid_on = 0; return ESP_OK; }
esp_err_t esp_read_mac(uint8_t *mac, esp_mac_type_t t) { (void)t; static const uint8_t m[6] = {0x10, 0x06, 0x1c, 0x17, 0x21, 0xa6}; memcpy(mac, m, 6); return ESP_OK; }
void esp_fill_random(void *b, size_t n) { memset(b, 0x5a, n); }

static esp_gap_ble_cb_t gap_cb;
static esp_gatts_cb_t gatts_cb;
static int adv_starts, adv_stops, disconnects, sec_rsp_accept = -1, static_pk_set, removes;
static uint32_t static_pk;
static uint8_t adv_raw[31], rsp_raw[31];
static int adv_raw_len, rsp_raw_len;
static esp_ble_adv_params_t last_adv;
static uint8_t last_notify[600];
static int last_notify_len, notifies;
static esp_gatt_status_t last_rsp_status;
static esp_gatt_rsp_t last_rsp;
static int rsp_count;
static uint16_t next_handle = 0x28;
static esp_gatts_attr_db_t *tables[8];
static uint8_t table_len[8];
static esp_ble_bond_dev_t bond_list[3];
static int nbonds;

esp_err_t esp_ble_gap_register_callback(esp_gap_ble_cb_t cb) { gap_cb = cb; return ESP_OK; }
esp_err_t esp_ble_gatts_register_callback(esp_gatts_cb_t cb) { gatts_cb = cb; return ESP_OK; }
esp_err_t esp_ble_gatts_app_register(uint16_t id)
{
    esp_ble_gatts_cb_param_t p = {0};
    p.reg.status = ESP_GATT_OK;
    p.reg.app_id = id;
    gatts_cb(ESP_GATTS_REG_EVT, 3, &p);
    return ESP_OK;
}
esp_err_t esp_ble_gatts_app_unregister(esp_gatt_if_t i) { (void)i; return ESP_OK; }
esp_err_t esp_ble_gatts_create_attr_tab(const esp_gatts_attr_db_t *db, esp_gatt_if_t i, uint16_t n, uint8_t inst)
{
    (void)i;
    tables[inst] = (esp_gatts_attr_db_t *)db;
    table_len[inst] = n;
    uint16_t h[80];
    for (int k = 0; k < n; k++) h[k] = next_handle++;
    esp_ble_gatts_cb_param_t p = {0};
    p.add_attr_tab.status = ESP_GATT_OK;
    p.add_attr_tab.svc_inst_id = inst;
    p.add_attr_tab.num_handle = n;
    p.add_attr_tab.handles = h;
    gatts_cb(ESP_GATTS_CREAT_ATTR_TAB_EVT, 3, &p);
    return ESP_OK;
}
esp_err_t esp_ble_gatts_start_service(uint16_t h) { (void)h; return ESP_OK; }
esp_err_t esp_ble_gatts_send_response(esp_gatt_if_t i, uint16_t c, uint32_t t, esp_gatt_status_t s, esp_gatt_rsp_t *r)
{
    (void)i; (void)c; (void)t;
    last_rsp_status = s;
    if (r) last_rsp = *r; else memset(&last_rsp, 0, sizeof(last_rsp));
    rsp_count++;
    return ESP_OK;
}
esp_err_t esp_ble_gatts_send_indicate(esp_gatt_if_t i, uint16_t c, uint16_t h, uint16_t len, uint8_t *v, bool conf)
{
    (void)i; (void)c; (void)h; (void)conf;
    memcpy(last_notify, v, len);
    last_notify_len = len;
    notifies++;
    return ESP_OK;
}
esp_err_t esp_ble_gap_config_adv_data_raw(uint8_t *r, uint32_t n) { memcpy(adv_raw, r, n); adv_raw_len = n; return ESP_OK; }
esp_err_t esp_ble_gap_config_scan_rsp_data_raw(uint8_t *r, uint32_t n) { memcpy(rsp_raw, r, n); rsp_raw_len = n; return ESP_OK; }
esp_err_t esp_ble_gap_start_advertising(esp_ble_adv_params_t *a) { last_adv = *a; adv_starts++; return ESP_OK; }
esp_err_t esp_ble_gap_stop_advertising(void) { adv_stops++; return ESP_OK; }
esp_err_t esp_ble_gap_disconnect(esp_bd_addr_t a) { (void)a; disconnects++; return ESP_OK; }
esp_err_t esp_ble_gap_set_rand_addr(esp_bd_addr_t a) { (void)a; return ESP_OK; }
esp_err_t esp_ble_gap_clear_whitelist(void) { return ESP_OK; }
esp_err_t esp_ble_gap_update_whitelist(bool add, esp_bd_addr_t a, esp_ble_wl_addr_type_t t) { (void)add; (void)a; (void)t; return ESP_OK; }
esp_err_t esp_ble_gap_set_device_name(const char *n) { (void)n; return ESP_OK; }
esp_err_t esp_ble_gap_set_security_param(esp_ble_sm_param_t p, void *v, uint8_t len)
{
    if (p == ESP_BLE_SM_SET_STATIC_PASSKEY) { memcpy(&static_pk, v, len); static_pk_set = 1; }
    if (p == ESP_BLE_SM_CLEAR_STATIC_PASSKEY) static_pk_set = 0;
    return ESP_OK;
}
esp_err_t esp_ble_gap_security_rsp(esp_bd_addr_t a, bool accept) { (void)a; sec_rsp_accept = accept; return ESP_OK; }
esp_err_t esp_ble_confirm_reply(esp_bd_addr_t a, bool accept) { (void)a; (void)accept; return ESP_OK; }
int esp_ble_get_bond_device_num(void) { return nbonds; }
esp_err_t esp_ble_get_bond_device_list(int *n, esp_ble_bond_dev_t *l) { *n = nbonds; memcpy(l, bond_list, nbonds * sizeof(*l)); return ESP_OK; }
esp_err_t esp_ble_remove_bond_device(esp_bd_addr_t a)
{
    for (int i = 0; i < nbonds; i++)
        if (!memcmp(bond_list[i].bd_addr, a, 6)) { bond_list[i] = bond_list[--nbonds]; removes++; return ESP_OK; }
    return ESP_FAIL;
}

/* ---- a Muse-like application --------------------------------------------------------- */
static const ble_uuid128_t SVC = BLE_UUID128_INIT(0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x10);
static const ble_uuid128_t RX = BLE_UUID128_INIT(0x11, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x10);
static const ble_uuid128_t TX = BLE_UUID128_INIT(0x12, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x10);
static const ble_uuid128_t MUSE = BLE_UUID128_INIT(0x21, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x10);
static const ble_uuid128_t CMD = BLE_UUID128_INIT(0x22, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x10);
static uint16_t rx_h, tx_h, cmd_h;
static uint8_t rx_got[600];
static uint16_t rx_len;
static int rx_writes;

static int rx_cb(uint16_t c, uint16_t a, struct ble_gatt_access_ctxt *x, void *arg)
{
    (void)c; (void)a; (void)arg;
    if (x->op != BLE_GATT_ACCESS_OP_WRITE_CHR) return BLE_ATT_ERR_UNLIKELY;
    ble_hs_mbuf_to_flat(x->om, rx_got, sizeof(rx_got), &rx_len);
    rx_writes++;
    return 0;
}
static int tx_cb(uint16_t c, uint16_t a, struct ble_gatt_access_ctxt *x, void *arg)
{
    (void)c; (void)a; (void)arg;
    if (x->op != BLE_GATT_ACCESS_OP_READ_CHR) return BLE_ATT_ERR_UNLIKELY;
    return os_mbuf_append(x->om, "idle", 4) ? BLE_ATT_ERR_INSUFFICIENT_RES : 0;
}
static const struct ble_gatt_chr_def chrs[] = {
    { .uuid = &RX.u, .access_cb = rx_cb, .flags = BLE_GATT_CHR_F_WRITE | BLE_GATT_CHR_F_WRITE_NO_RSP, .val_handle = &rx_h },
    { .uuid = &TX.u, .access_cb = tx_cb, .flags = BLE_GATT_CHR_F_READ | BLE_GATT_CHR_F_NOTIFY, .val_handle = &tx_h },
    { 0 },
};
static const struct ble_gatt_chr_def muse_chrs[] = {
    { .uuid = &CMD.u, .access_cb = tx_cb,
      .flags = BLE_GATT_CHR_F_READ | BLE_GATT_CHR_F_READ_AUTHEN | BLE_GATT_CHR_F_WRITE | BLE_GATT_CHR_F_WRITE_AUTHEN | BLE_GATT_CHR_F_NOTIFY,
      .val_handle = &cmd_h },
    { 0 },
};
static const struct ble_gatt_svc_def svcs[] = { { .type = BLE_GATT_SVC_TYPE_PRIMARY, .uuid = &SVC.u, .characteristics = chrs }, { 0 } };
static const struct ble_gatt_svc_def muse_svcs[] = { { .type = BLE_GATT_SVC_TYPE_PRIMARY, .uuid = &MUSE.u, .characteristics = muse_chrs }, { 0 } };

static int synced, connects, disc_reason, mtu, sub_notify = -1, enc_status = -1, enc_auth, adv_done, passkeys;
static uint16_t conn = BLE_HS_CONN_HANDLE_NONE;
static int gap(struct ble_gap_event *e, void *arg)
{
    (void)arg;
    switch (e->type) {
    case BLE_GAP_EVENT_CONNECT: connects++; conn = e->connect.conn_handle; break;
    case BLE_GAP_EVENT_DISCONNECT: disc_reason = e->disconnect.reason; conn = BLE_HS_CONN_HANDLE_NONE; break;
    case BLE_GAP_EVENT_MTU: mtu = e->mtu.value; break;
    case BLE_GAP_EVENT_SUBSCRIBE: if (e->subscribe.attr_handle == tx_h) sub_notify = e->subscribe.cur_notify; break;
    case BLE_GAP_EVENT_ADV_COMPLETE: adv_done = e->adv_complete.reason; break;
    case BLE_GAP_EVENT_PASSKEY_ACTION: {
        passkeys++;
        struct ble_sm_io io = { .action = BLE_SM_IOACT_DISP, .passkey = 654321 };
        ble_sm_inject_io(e->passkey.conn_handle, &io);
        break;
    }
    case BLE_GAP_EVENT_ENC_CHANGE: {
        enc_status = e->enc_change.status;
        struct ble_gap_conn_desc d;
        if (!ble_gap_conn_find(e->enc_change.conn_handle, &d)) enc_auth = d.sec_state.encrypted && d.sec_state.authenticated;
        break;
    }
    }
    return 0;
}
static void on_sync(void) { synced++; }
static void host_task(void *arg) { (void)arg; nimble_port_run(); nimble_port_freertos_deinit(); }

static const esp_bd_addr_t PHONE = {0x6c, 0x11, 0x22, 0x33, 0x44, 0x55};
static void gatts(esp_gatts_cb_event_t e, esp_ble_gatts_cb_param_t *p) { gatts_cb(e, 3, p); pump(); }

static void start_stack(void)
{
    CHECK(nimble_port_init() == ESP_OK);
    CHECK(ble_gatts_count_cfg(svcs) == 0 && ble_gatts_add_svcs(svcs) == 0);
    CHECK(ble_gatts_add_svcs(muse_svcs) == 0);
    ble_hs_cfg.sync_cb = on_sync;
    ble_hs_cfg.sm_io_cap = BLE_SM_IO_CAP_DISP_ONLY;
    ble_hs_cfg.sm_bonding = ble_hs_cfg.sm_mitm = ble_hs_cfg.sm_sc = 1;
    nimble_port_freertos_init(host_task);
    pump();
}

static void scenario_setup_link(void)
{
    start_stack();
    CHECK(ctrl_mode == ESP_BT_MODE_BTDM && !ble_mem_released);
    CHECK(synced == 1);
    CHECK(rx_h && tx_h && cmd_h && rx_h != tx_h);
    CHECK(table_len[0] == 6 && table_len[1] == 4);   /* svc + (decl,val) + (decl,val,cccd) */
    CHECK(tables[1][2].att_desc.perm == (ESP_GATT_PERM_READ_ENC_MITM | ESP_GATT_PERM_WRITE_ENC_MITM));
    CHECK(tables[0][2].attr_control.auto_rsp == ESP_GATT_RSP_BY_APP);

    /* advertising as ble_server does it */
    uint8_t mfg[] = {0xff, 0xff, 0x00};
    struct ble_hs_adv_fields adv = {0};
    adv.flags = BLE_HS_ADV_F_DISC_GEN | BLE_HS_ADV_F_BREDR_UNSUP;
    adv.uuids128 = &SVC; adv.num_uuids128 = 1; adv.uuids128_is_complete = 1;
    adv.mfg_data = mfg; adv.mfg_data_len = sizeof(mfg);
    CHECK(ble_gap_adv_set_fields(&adv) == 0);
    CHECK(adv_raw_len == 3 + 18 + 5 && adv_raw[3] == 17 && adv_raw[4] == 0x07 && adv_raw[5] == 0x01);
    const char *name = "MuseGadget-1721A4";
    struct ble_hs_adv_fields rsp = { .name = (const uint8_t *)name, .name_len = strlen(name), .name_is_complete = 1 };
    CHECK(ble_gap_adv_rsp_set_fields(&rsp) == 0 && rsp_raw[1] == 0x09 && rsp_raw_len == 2 + 17);
    struct ble_gap_adv_params ap = { .conn_mode = BLE_GAP_CONN_MODE_UND, .disc_mode = BLE_GAP_DISC_MODE_GEN };
    CHECK(ble_gap_adv_start(BLE_OWN_ADDR_PUBLIC, NULL, BLE_HS_FOREVER, &ap, gap, NULL) == 0);
    CHECK(adv_starts == 1 && last_adv.adv_type == ADV_TYPE_IND && last_adv.adv_int_min == 0x30);
    CHECK(ble_gap_adv_start(BLE_OWN_ADDR_PUBLIC, NULL, BLE_HS_FOREVER, &ap, gap, NULL) == BLE_HS_EALREADY);

    /* iPhone connects */
    esp_ble_gatts_cb_param_t p = {0};
    p.connect.conn_id = 0;
    memcpy(p.connect.remote_bda, PHONE, 6);
    p.connect.ble_addr_type = BLE_ADDR_TYPE_RANDOM;
    gatts(ESP_GATTS_CONNECT_EVT, &p);
    CHECK(connects == 1 && conn == 0 && !ble_gap_adv_active());
    struct ble_gap_conn_desc d;
    CHECK(ble_gap_conn_find(0, &d) == 0 && d.peer_id_addr.type == BLE_ADDR_RANDOM && d.peer_id_addr.val[0] == 0x55 && d.peer_id_addr.val[5] == 0x6c);

    memset(&p, 0, sizeof(p)); p.mtu.conn_id = 0; p.mtu.mtu = 185;
    gatts(ESP_GATTS_MTU_EVT, &p);
    CHECK(mtu == 185);

    /* subscribe to TX notifications (CCCD = handle after TX value) */
    uint8_t on[2] = {1, 0};
    memset(&p, 0, sizeof(p));
    p.write.conn_id = 0; p.write.trans_id = 7; p.write.handle = tx_h + 1; p.write.need_rsp = true; p.write.len = 2; p.write.value = on;
    gatts(ESP_GATTS_WRITE_EVT, &p);
    CHECK(sub_notify == 1 && last_rsp_status == ESP_GATT_OK);

    /* read TX */
    memset(&p, 0, sizeof(p)); p.read.conn_id = 0; p.read.trans_id = 8; p.read.handle = tx_h; p.read.need_rsp = true;
    gatts(ESP_GATTS_READ_EVT, &p);
    CHECK(last_rsp_status == ESP_GATT_OK && last_rsp.attr_value.len == 4 && !memcmp(last_rsp.attr_value.value, "idle", 4));

    /* short write without response, then a long (prepared) write of 300 bytes */
    uint8_t cmd[300];
    for (int i = 0; i < 300; i++) cmd[i] = (uint8_t)i;
    memset(&p, 0, sizeof(p)); p.write.conn_id = 0; p.write.handle = rx_h; p.write.len = 20; p.write.value = cmd;
    int before = rsp_count;
    gatts(ESP_GATTS_WRITE_EVT, &p);
    CHECK(rx_writes == 1 && rx_len == 20 && rsp_count == before);
    for (int off = 0; off < 300; off += 120) {
        memset(&p, 0, sizeof(p));
        p.write.conn_id = 0; p.write.trans_id = 9; p.write.handle = rx_h; p.write.need_rsp = true; p.write.is_prep = true;
        p.write.offset = off; p.write.len = off + 120 > 300 ? 300 - off : 120; p.write.value = cmd + off;
        gatts(ESP_GATTS_WRITE_EVT, &p);
        CHECK(last_rsp_status == ESP_GATT_OK && last_rsp.attr_value.offset == off);
    }
    CHECK(rx_writes == 1);
    memset(&p, 0, sizeof(p)); p.exec_write.conn_id = 0; p.exec_write.trans_id = 10; p.exec_write.exec_write_flag = ESP_GATT_PREP_WRITE_EXEC;
    gatts(ESP_GATTS_EXEC_WRITE_EVT, &p);
    CHECK(rx_writes == 2 && rx_len == 300 && !memcmp(rx_got, cmd, 300));

    /* notify consumes the mbuf */
    CHECK(ble_gatts_notify_custom(0, tx_h, ble_hs_mbuf_from_flat("hello", 5)) == 0 && last_notify_len == 5);
    CHECK(ble_gatts_notify_custom(5, tx_h, ble_hs_mbuf_from_flat("x", 1)) == BLE_HS_ENOTCONN);

    /* pairing: Muse's passkey reaches Bluedroid before the pairing is accepted */
    esp_ble_gap_cb_param_t g = {0};
    memcpy(g.ble_security.ble_req.bd_addr, PHONE, 6);
    gap_cb(ESP_GAP_BLE_SEC_REQ_EVT, &g); pump();
    CHECK(passkeys == 1 && static_pk_set && static_pk == 654321 && sec_rsp_accept == 1);
    memset(&g, 0, sizeof(g));
    memcpy(g.ble_security.auth_cmpl.bd_addr, PHONE, 6);
    g.ble_security.auth_cmpl.success = true;
    g.ble_security.auth_cmpl.auth_mode = ESP_LE_AUTH_REQ_SC_MITM_BOND;
    gap_cb(ESP_GAP_BLE_AUTH_CMPL_EVT, &g); pump();
    CHECK(enc_status == 0 && enc_auth == 1 && !static_pk_set);

    /* bond store, as ble_server_forget_bonds and muse_ble use it */
    memcpy(bond_list[0].bd_addr, PHONE, 6); bond_list[0].bd_addr_type = BLE_ADDR_TYPE_RANDOM;
    bond_list[0].bond_key.key_mask = ESP_BLE_ENC_KEY_MASK | ESP_BLE_ID_KEY_MASK;
    nbonds = 1;
    struct ble_store_key_sec k = { .peer_addr = d.peer_id_addr };
    struct ble_store_value_sec v;
    CHECK(ble_store_read_peer_sec(&k, &v) == 0 && v.sc && v.ltk_present);
    ble_addr_t peers[3]; int n = 0;
    CHECK(ble_store_util_bonded_peers(peers, &n, 3) == 0 && n == 1 && !ble_addr_cmp(&peers[0], &d.peer_id_addr));

    /* the phone ends the link: NimBLE reason 0x213 (531), as in DIAGNOSTIC-IOS.md */
    memset(&p, 0, sizeof(p)); p.disconnect.conn_id = 0; memcpy(p.disconnect.remote_bda, PHONE, 6); p.disconnect.reason = 0x13;
    gatts(ESP_GATTS_DISCONNECT_EVT, &p);
    CHECK(disc_reason == 531 && conn == BLE_HS_CONN_HANDLE_NONE && ble_gap_conn_find(0, &d) == BLE_HS_ENOTCONN);
    CHECK(ble_store_clear() == 0 && nbonds == 0);

    /* timed advertising turn ends with ADV_COMPLETE / ETIMEOUT */
    CHECK(ble_gap_adv_start(BLE_OWN_ADDR_PUBLIC, NULL, 1500, &ap, gap, NULL) == 0);
    advance(1600000);
    CHECK(adv_done == BLE_HS_ETIMEOUT && !ble_gap_adv_active());
    printf("%s setup link: table, adv, connect, MTU, CCCD, read, long write, notify, passkey, bonds, 531, adv turn\n",
           failures ? "FAIL" : "PASS");
}

static void scenario_modes(void)
{
    int f0 = failures;
    /* BLE up (dual mode): the headset joins without a restart */
    CHECK(bt_core_acquire(BT_CORE_CLASSIC) == ESP_OK && ctrl_mode == ESP_BT_MODE_BTDM);
    /* setup ends: BLE leaves, the controller stays for the headset */
    current = &host_task_obj;
    CHECK(nimble_port_stop() == 0);   /* from the host task itself: the loop ends after this event */
    current = &test_task_obj;
    CHECK(nimble_port_stop() == BLE_HS_ETIMEOUT);   /* from another task, host not running here */
    host_fn(NULL);                                  /* the loop meets the stop sentinel and returns */
    CHECK(nimble_port_deinit() == ESP_OK && ctrl_mode == ESP_BT_MODE_BTDM && bt_core_users() == BT_CORE_CLASSIC);
    CHECK(esp_bt_mem_release(ESP_BT_MODE_BLE) == ESP_OK && !ble_mem_released);   /* Muse's release, headset still on */
    bt_core_release(BT_CORE_CLASSIC);
    CHECK(ctrl_mode == 0 && !bluedroid_on);
    /* next boot, normal use: classic first releases the BLE memory */
    CHECK(bt_core_acquire(BT_CORE_CLASSIC) == ESP_OK && ctrl_mode == ESP_BT_MODE_CLASSIC_BT && ble_mem_released);
    CHECK(nimble_port_init() == ESP_ERR_INVALID_STATE && !bt_core_ble_available());
    bt_core_release(BT_CORE_CLASSIC);
    CHECK(bt_core_acquire(BT_CORE_BLE) == ESP_ERR_INVALID_STATE);   /* gone until restart */
    printf("%s modes: BLE first is dual mode, classic first releases BLE memory, BLE then refused\n",
           failures == f0 ? "PASS" : "FAIL");
}

int main(void)
{
    scenario_setup_link();
    scenario_modes();
    printf("%d failure(s)\n", failures);
    return failures != 0;
}
