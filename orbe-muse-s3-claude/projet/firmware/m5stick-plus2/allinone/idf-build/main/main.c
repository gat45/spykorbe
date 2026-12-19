// Probe: pull every symbol of the layer into the link, as Muse would.
#include <string.h>
#include "host/ble_hs.h"
#include "nimble/nimble_port.h"
#include "nimble/nimble_port_freertos.h"
#include "host/ble_store.h"
#include "esp_log.h"
static const ble_uuid128_t SVC = BLE_UUID128_INIT(1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16);
static const ble_uuid128_t CHR = BLE_UUID128_INIT(2,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16);
static uint16_t h;
static int acc(uint16_t c, uint16_t a, struct ble_gatt_access_ctxt *x, void *arg) { return os_mbuf_append(x->om, "ok", 2); }
static const struct ble_gatt_chr_def chrs[] = { { .uuid = &CHR.u, .access_cb = acc, .flags = BLE_GATT_CHR_F_READ | BLE_GATT_CHR_F_NOTIFY | BLE_GATT_CHR_F_WRITE_AUTHEN, .val_handle = &h }, { 0 } };
static const struct ble_gatt_svc_def svcs[] = { { .type = BLE_GATT_SVC_TYPE_PRIMARY, .uuid = &SVC.u, .characteristics = chrs }, { 0 } };
static int gap(struct ble_gap_event *e, void *a)
{
    if (e->type == BLE_GAP_EVENT_PASSKEY_ACTION) { struct ble_sm_io io = { .action = BLE_SM_IOACT_DISP, .passkey = 123456 }; ble_sm_inject_io(e->passkey.conn_handle, &io); }
    if (e->type == BLE_GAP_EVENT_SUBSCRIBE && e->subscribe.cur_notify) ble_gatts_notify_custom(e->subscribe.conn_handle, h, ble_hs_mbuf_from_flat("hi", 2));
    return 0;
}
static void sync_cb(void)
{
    struct ble_hs_adv_fields f = { .flags = BLE_HS_ADV_F_DISC_GEN | BLE_HS_ADV_F_BREDR_UNSUP, .uuids128 = &SVC, .num_uuids128 = 1, .uuids128_is_complete = 1 };
    ble_gap_adv_set_fields(&f);
    struct ble_gap_adv_params p = { .conn_mode = BLE_GAP_CONN_MODE_UND, .disc_mode = BLE_GAP_DISC_MODE_GEN };
    ble_gap_adv_start(BLE_OWN_ADDR_PUBLIC, NULL, BLE_HS_FOREVER, &p, gap, NULL);
    ble_addr_t peers[3]; int n = 0; ble_store_util_bonded_peers(peers, &n, 3);
    ESP_LOGI("probe", "advertising, %d bond(s)", n);
}
static void host(void *a) { nimble_port_run(); nimble_port_freertos_deinit(); }
void app_main(void)
{
    if (nimble_port_init() != ESP_OK) return;
    ble_gatts_count_cfg(svcs); ble_gatts_add_svcs(svcs);
    ble_hs_cfg.sync_cb = sync_cb; ble_hs_cfg.sm_io_cap = BLE_SM_IO_CAP_DISP_ONLY; ble_hs_cfg.sm_bonding = ble_hs_cfg.sm_mitm = ble_hs_cfg.sm_sc = 1;
    nimble_port_freertos_init(host);
}
