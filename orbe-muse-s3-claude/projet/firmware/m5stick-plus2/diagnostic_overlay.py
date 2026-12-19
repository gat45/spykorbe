"""Optional Plus2 probe on a new SDK copy AFTER patch_sdk.py. No serial access."""
import argparse
from pathlib import Path


def unique(text, source, replacement):
    if text.count(source) != 1:
        raise ValueError(f"SDK marker changed: {source[:75]}")
    return text.replace(source, replacement)


def annotate_ble(c):
    # All fields below are owned by the single NimBLE host event loop. On
    # teardown SUBSCRIBE/TERM may precede DISCONNECT, so keep the full history.
    mark = "static uint16_t s_mtu = 23;"
    c = unique(c, mark, """
#if CONFIG_BT_NIMBLE_MAX_CONNECTIONS != 1
#error "This probe requires the single-link Plus2 profile"
#endif
static struct {
    int64_t start;
    unsigned interval, mtu_event, subscribed, written_cccd, restored_cccd;
    unsigned reads, writes, write_error, updates, dma_start, block_start;
} orb_link;
""" + mark)
    mark = "                s_conn_handle = event->connect.conn_handle;"
    c = unique(c, mark, mark + """
                memset(&orb_link, 0, sizeof(orb_link));
                orb_link.start = esp_timer_get_time();
                orb_link.dma_start = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA);
                orb_link.block_start = heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA);
                struct ble_gap_conn_desc orb_desc;
                if (ble_gap_conn_find(s_conn_handle, &orb_desc) == 0)
                    orb_link.interval = orb_desc.conn_itvl;""")
    mark = '            ESP_LOGI(TAG, "disconnect reason='
    c = unique(c, mark, """            if (orb_link.start && event->disconnect.conn.conn_handle == s_conn_handle) {
                unsigned ms = (unsigned)((esp_timer_get_time() - orb_link.start) / 1000);
                ESP_LOGI(TAG, "orb_ble ms=%u interval=%u updates=%u mtu_event=%u sub_ever=%u cccd=%u restored=%u reads=%u writes=%u err=%u",
                    ms, orb_link.interval, orb_link.updates, orb_link.mtu_event,
                    orb_link.subscribed, orb_link.written_cccd, orb_link.restored_cccd,
                    orb_link.reads, orb_link.writes, orb_link.write_error);
                ESP_LOGI(TAG, "orb_dma start=%u block_start=%u end=%u block_end=%u",
                    orb_link.dma_start, orb_link.block_start,
                    (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA),
                    (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA));
                orb_link.start = 0;
            }
""" + mark)
    mark = "                s_subscribed = event->subscribe.cur_notify;"
    c = unique(c, mark, mark + """
                if (event->subscribe.conn_handle == s_conn_handle) {
                    orb_link.subscribed |= !!event->subscribe.cur_notify;
                    orb_link.written_cccd |= event->subscribe.reason == BLE_GAP_SUBSCRIBE_REASON_WRITE;
                    orb_link.restored_cccd |= event->subscribe.reason == BLE_GAP_SUBSCRIBE_REASON_RESTORE;
                }""")
    mark = "        case BLE_GAP_EVENT_MTU:"
    c = unique(c, mark, """        case BLE_GAP_EVENT_CONN_UPDATE:
            if (event->conn_update.conn_handle == s_conn_handle) orb_link.updates++;
            break;
""" + mark + """
            if (event->mtu.conn_handle == s_conn_handle) orb_link.mtu_event = 1;""")
    mark = "    int rc = rx_access(conn_handle, attr_handle, ctxt, arg);"
    c = unique(c, mark, mark + """
    if (conn_handle == s_conn_handle) {
        orb_link.writes++;
        if (rc) orb_link.write_error = (unsigned)rc;
    }""")
    mark = "static int tx_access_cb(uint16_t conn_handle, uint16_t attr_handle,"
    before, after = c.split(mark)
    return before + mark + after.replace("{", """{
    if (conn_handle == s_conn_handle) orb_link.reads++;""", 1)


def annotate_wifi(c, long_scan):
    mark = "    esp_err_t err = esp_wifi_scan_start(&sc, true);"
    timing = """    if (!target_ssid && !channel) {
        sc.scan_time.active.min = 30;
        sc.scan_time.active.max = 180;
    }
""" if long_scan else ""
    c = unique(c, mark, timing + """    int64_t orb_scan_start = esp_timer_get_time();
""" + mark + """
    unsigned orb_scan_ms = (unsigned)((esp_timer_get_time() - orb_scan_start) / 1000);""")
    mark = '    ESP_LOGI(TAG, "scan complete, %d APs found", total);'
    return unique(c, mark, mark + """
    if (!target_ssid && !channel)
        ESP_LOGI(TAG, "orb_wifi ms=%u min=%u max=%u aps=%u", orb_scan_ms,
            (unsigned)sc.scan_time.active.min, (unsigned)sc.scan_time.active.max, (unsigned)total);""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sdk", type=Path)
    parser.add_argument("--long-scan", action="store_true")
    args = parser.parse_args()
    ble = args.sdk / "main/ble_server.c"
    wifi = args.sdk / "main/wifi_mgr.c"
    b = annotate_ble(ble.read_text())
    w = annotate_wifi(wifi.read_text(), args.long_scan)
    ble.write_text(b)
    wifi.write_text(w)
