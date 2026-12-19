// Shared controller + Bluedroid lifetime for Muse BLE and the headset.
#define BT_CORE_NO_REDIRECT
#include "bt_core.h"
#include "esp_bt.h"
#include "esp_bt_main.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

static const char *TAG = "bt_core";
static SemaphoreHandle_t s_lock;
static StaticSemaphore_t s_lock_buf;
static unsigned s_users;            // bitmask of bt_core_user_t
static bool s_ble_released;         // BLE controller memory gone for this boot
static esp_bt_mode_t s_mode;        // enabled controller mode, 0 when off

static void lock(void)
{
    if (!s_lock) s_lock = xSemaphoreCreateMutexStatic(&s_lock_buf);
    xSemaphoreTake(s_lock, portMAX_DELAY);
}
static void unlock(void) { xSemaphoreGive(s_lock); }

bool bt_core_ble_available(void)
{
    lock();
    bool ok = !s_ble_released && (s_mode == 0 || s_mode == ESP_BT_MODE_BTDM);
    unlock();
    return ok;
}

unsigned bt_core_users(void) { return s_users; }

static esp_err_t start(esp_bt_mode_t mode)
{
    esp_err_t e = ESP_OK;
    if (mode == ESP_BT_MODE_CLASSIC_BT && !s_ble_released) {
        // Normal use: give the BLE controller's memory back before init.
        e = esp_bt_controller_mem_release(ESP_BT_MODE_BLE);
        if (e == ESP_OK) s_ble_released = true;
        else ESP_LOGW(TAG, "BLE memory release: %s", esp_err_to_name(e));
    }
    esp_bt_controller_config_t cfg = BT_CONTROLLER_INIT_CONFIG_DEFAULT();
    if ((e = esp_bt_controller_init(&cfg)) != ESP_OK) return e;
    if ((e = esp_bt_controller_enable(mode)) != ESP_OK) {
        esp_bt_controller_deinit();
        return e;
    }
    esp_bluedroid_config_t host = BT_BLUEDROID_INIT_CONFIG_DEFAULT();
    if ((e = esp_bluedroid_init_with_cfg(&host)) != ESP_OK ||
        (e = esp_bluedroid_enable()) != ESP_OK) {
        esp_bluedroid_deinit();
        esp_bt_controller_disable();
        esp_bt_controller_deinit();
        return e;
    }
    s_mode = mode;
    ESP_LOGI(TAG, "controller %s", mode == ESP_BT_MODE_BTDM ? "dual mode (phone setup)" : "classic only");
    return ESP_OK;
}

esp_err_t bt_core_acquire(bt_core_user_t who)
{
    lock();
    esp_err_t e = ESP_OK;
    if (s_users & who) goto out;
    if (!s_mode) {
        if (who == BT_CORE_BLE && s_ble_released) { e = ESP_ERR_INVALID_STATE; goto out; }
        e = start(who == BT_CORE_BLE ? ESP_BT_MODE_BTDM : ESP_BT_MODE_CLASSIC_BT);
    } else if (who == BT_CORE_BLE && s_mode != ESP_BT_MODE_BTDM) {
        // Classic only this boot: BLE memory is gone, phone setup needs a restart.
        e = ESP_ERR_INVALID_STATE;
    }
    if (e == ESP_OK) s_users |= who;
out:
    unlock();
    if (e != ESP_OK) ESP_LOGW(TAG, "%s refused: %s", who == BT_CORE_BLE ? "BLE" : "classic", esp_err_to_name(e));
    return e;
}

void bt_core_release(bt_core_user_t who)
{
    lock();
    if (!(s_users & who)) { unlock(); return; }
    s_users &= ~who;
    if (!s_users && s_mode) {
        esp_bluedroid_disable();
        esp_bluedroid_deinit();
        esp_bt_controller_disable();
        esp_bt_controller_deinit();
        s_mode = 0;
        ESP_LOGI(TAG, "controller off");
    }
    unlock();
}

esp_err_t bt_core_mem_release(esp_bt_mode_t mode)
{
    // Muse calls esp_bt_mem_release(BLE) when phone setup ends. With the
    // headset still on the dual-mode controller this must not touch memory.
    lock();
    esp_err_t e = ESP_OK;
    if (mode == ESP_BT_MODE_BLE && s_mode) {
        ESP_LOGI(TAG, "BLE memory kept: controller still used by the headset");
    } else {
        e = esp_bt_controller_mem_release(ESP_BT_MODE_BLE);
        if (e == ESP_OK) s_ble_released = true;
    }
    unlock();
    return e;
}
