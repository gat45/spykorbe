"""Adapt the pinned Plus2 build only. Fail closed if SDK markers change."""
from pathlib import Path
import sys
main=Path(sys.argv[1])/"main"
def replace(path, old, new):
    text=path.read_text()
    if new in text:
        return
    if text.count(old)!=1:
        raise ValueError(f"Unexpected SDK source in {path}")
    path.write_text(text.replace(old,new))

wifi=main/"wifi_mgr.c"
replace(wifi,'''    wifi_country_t country = {
        .cc = "US", .schan = 1, .nchan = 13,
        .policy = WIFI_COUNTRY_POLICY_MANUAL,
    };
    ESP_ERROR_CHECK(esp_wifi_set_country(&country));''',
'''    // Keep IDF's world-safe default and automatic 802.11d policy.''')
replace(wifi,'''        wifi_country_t cc;
        esp_wifi_get_country(&cc);
        ESP_LOGI(TAG, "starting wifi scan (country=%s ch=%d-%d%s)...",''',
'''        wifi_country_t cc = {0};
        if (esp_wifi_get_country(&cc) != ESP_OK) {
            ESP_LOGW(TAG, "wifi country unavailable");
        }
        ESP_LOGI(TAG, "starting wifi scan (country=%.3s ch=%d-%d%s)...",''')

ble=main/"ble_server.c"
replace(ble,'#include "ble_server.h"', '#include "ble_server.h"\n#include "esp_heap_caps.h"')
replace(ble,'            ESP_LOGI(TAG, "disconnect reason=%d", event->disconnect.reason);',
'''            ESP_LOGI(TAG, "disconnect reason=%d mtu=%u notify=%d ram=%u block=%u",
                    event->disconnect.reason, (unsigned)s_mtu, (int)s_subscribed,
                    (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT),
                    (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT));''')
replace(ble,'                    xTaskCreate(client_connected_task, "ble_conn", 4096, NULL, 5, NULL);',
'''                    if (xTaskCreate(client_connected_task, "ble_conn", 4096, NULL, 5, NULL)!=pdPASS) {
                        ESP_LOGE(TAG, "BLE setup task allocation failed");
                        ble_server_delayed_disconnect(300);
                    }''')
