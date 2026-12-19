// Diagnostic D only. Include before app_main and call radio_test() instead of Muse.
#include "nvs_flash.h"
#include "esp_wifi.h"
#include "esp_timer.h"
#include "nimble/nimble_port.h"
#include "nimble/nimble_port_freertos.h"
#include "host/ble_hs.h"
#include "services/gap/ble_svc_gap.h"
#include "services/gatt/ble_svc_gatt.h"

static int probe_read(uint16_t conn, uint16_t attr, struct ble_gatt_access_ctxt *ctx, void *arg) {
    printf("RADIO read remote=%d\n", conn != BLE_HS_CONN_HANDLE_NONE);
    return os_mbuf_append(ctx->om, "M5-OK", 5) ? BLE_ATT_ERR_INSUFFICIENT_RES : 0;
}
#define PROBE_UUID(n) BLE_UUID128_DECLARE(n,0x26,0x91,0x53,0x20,0xab,0x7d,0x95,0x22,0x45,0x77,0x19,0x78,0x04,0xd1,0x84)
static const struct ble_gatt_svc_def probe_services[] = {
    {.type=BLE_GATT_SVC_TYPE_PRIMARY, .uuid=PROBE_UUID(1),
     .characteristics=(const struct ble_gatt_chr_def[]){
         {.uuid=PROBE_UUID(2), .access_cb=probe_read, .flags=BLE_GATT_CHR_F_READ}, {0}}},
    {0}
};
static void probe_adv(void);
static int probe_event(struct ble_gap_event *ev, void *arg) {
    if (ev->type == BLE_GAP_EVENT_CONNECT) {
        printf("RADIO connect=%d\n", ev->connect.status);
        if (ev->connect.status) probe_adv();
    } else if (ev->type == BLE_GAP_EVENT_DISCONNECT) {
        printf("RADIO disconnect=%d\n", ev->disconnect.reason);
        probe_adv();
    }
    return 0;
}
static void probe_adv(void) {
    uint8_t addr;
    struct ble_hs_adv_fields f = {.flags=BLE_HS_ADV_F_DISC_GEN|BLE_HS_ADV_F_BREDR_UNSUP,
        .name=(uint8_t*)"M5-Radio", .name_len=8, .name_is_complete=1};
    struct ble_gap_adv_params p = {.conn_mode=BLE_GAP_CONN_MODE_UND,.disc_mode=BLE_GAP_DISC_MODE_GEN};
    int rc=ble_hs_id_infer_auto(0,&addr);
    if (!rc) rc=ble_gap_adv_set_fields(&f);
    if (!rc) rc=ble_gap_adv_start(addr,NULL,BLE_HS_FOREVER,&p,probe_event,NULL);
    printf("RADIO advertising=%d\n",rc);
}
static void probe_sync(void) {
    uint16_t h;
    int rc=ble_gatts_find_chr(PROBE_UUID(1),PROBE_UUID(2),NULL,&h);
    struct os_mbuf *om=NULL;
    if (!rc) rc=ble_att_svr_read_local(h,&om);
    printf("RADIO local_read_ok=%d\n", !rc && om && OS_MBUF_PKTLEN(om)==5 && !os_mbuf_cmpf(om,0,"M5-OK",5));
    if (om) os_mbuf_free_chain(om);
    probe_adv();
}
static void probe_host(void *arg) { nimble_port_run(); nimble_port_freertos_deinit(); }
static void radio_test(void) {
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    wifi_init_config_t cfg=WIFI_INIT_CONFIG_DEFAULT();
    cfg.nvs_enable=0;
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_start());
    for (int i=0;i<3;i++) {
        wifi_scan_config_t sc={0};
        if (i==1) { sc.scan_time.active.min=100; sc.scan_time.active.max=300; }
        if (i==2) { sc.scan_type=WIFI_SCAN_TYPE_PASSIVE; sc.scan_time.passive=300; }
        uint16_t n=0;
        int64_t t=esp_timer_get_time();
        esp_err_t rc=esp_wifi_scan_start(&sc,true);
        if (!rc) rc=esp_wifi_scan_get_ap_num(&n);
        printf("RADIO scan=%d rc=%d ms=%d aps=%u\n",i,rc,(int)((esp_timer_get_time()-t)/1000),n);
        esp_wifi_clear_ap_list();
    }
    ESP_ERROR_CHECK(esp_wifi_stop());
    ESP_ERROR_CHECK(esp_wifi_deinit());
    ESP_ERROR_CHECK(nimble_port_init());
    ble_svc_gap_init();
    ble_svc_gatt_init();
    ESP_ERROR_CHECK(ble_svc_gap_device_name_set("M5-Radio"));
    ESP_ERROR_CHECK(ble_gatts_count_cfg(probe_services));
    ESP_ERROR_CHECK(ble_gatts_add_svcs(probe_services));
    ble_hs_cfg.sync_cb=probe_sync;
    nimble_port_freertos_init(probe_host);
}
