// Plus2 M. Isolated A2DP source bench, no Muse service credentials.
#include <stdbool.h>
#include <unistd.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_wifi.h"
#include "nvs_flash.h"
#include "esp_bt.h"
#include "esp_bt_main.h"
#include "esp_gap_bt_api.h"
#include "esp_a2dp_api.h"
#include "monitor.h"
#include "player.h"
#include "retry.h"

extern const int16_t clip[] asm("_binary_reply_pcm_start");
extern const int16_t clip_end[] asm("_binary_reply_pcm_end");
extern unsigned plus2_sbc_format(unsigned *channels);

// Keep atomic counters and the state machine in internal DRAM. The ESP32
// lacks native atomic compare/exchange on external RAM.
static EXT_RAM_BSS_ATTR int16_t mono[VOICE_CAPACITY];
static player_t player = {.ring.mono = mono};
static QueueHandle_t events;
static atomic_bool overflow;
static const char *TAG = "plus2-m";
enum { READY, FOUND, SCAN_END, LINK, AUDIO, ACK, AUTH };
typedef struct {
    unsigned kind, a, b;
    esp_bd_addr_t addr;
    char name[33];
} Event;
static esp_bd_addr_t peers[10], target;
static unsigned count, rate, channels;
static bool ready, scanning, selected, dialing, linked, started, play;
static retry_t retry;
static int64_t deadline, suspend_at;

static void post(Event *e)
{
    if (!xQueueSend(events, e, 0) && e->kind != FOUND) atomic_store(&overflow, true);
}

static void gap(esp_bt_gap_cb_event_t event, esp_bt_gap_cb_param_t *p)
{
    Event e = {0};
    switch (event) {
    case ESP_BT_GAP_DISC_RES_EVT:
        e.kind = FOUND;
        memcpy(e.addr, p->disc_res.bda, sizeof e.addr);
        for (int i=0; i<p->disc_res.num_prop; ++i) {
            esp_bt_gap_dev_prop_t *prop = &p->disc_res.prop[i];
            uint8_t *name = NULL, len = 0;
            if (prop->type == ESP_BT_GAP_DEV_PROP_EIR) {
                name = esp_bt_gap_resolve_eir_data(prop->val, ESP_BT_EIR_TYPE_CMPL_LOCAL_NAME, &len);
                if (!name) name = esp_bt_gap_resolve_eir_data(prop->val, ESP_BT_EIR_TYPE_SHORT_LOCAL_NAME, &len);
            } else if (prop->type == ESP_BT_GAP_DEV_PROP_BDNAME && prop->len > 0) {
                name = prop->val;
                len = prop->len > 32 ? 32 : prop->len;
            }
            if (!name || !len) continue;
            for (int j=0; j<len && j<32 && name[j]; ++j)
                e.name[j] = name[j] >= 32 && name[j] <= 126 ? name[j] : '?';
            if (e.name[0]) { post(&e); break; }
        }
        break;
    case ESP_BT_GAP_DISC_STATE_CHANGED_EVT:
        if (p->disc_st_chg.state == ESP_BT_GAP_DISCOVERY_STOPPED) {
            e.kind = SCAN_END;
            post(&e);
        }
        break;
    case ESP_BT_GAP_AUTH_CMPL_EVT:
        e.kind = AUTH;
        e.a = p->auth_cmpl.stat;
        post(&e);
        break;
    case ESP_BT_GAP_PIN_REQ_EVT: {
        esp_bt_pin_code_t empty = {0};
        esp_bt_gap_pin_reply(p->pin_req.bda, false, 0, empty);
        break;
    }
    case ESP_BT_GAP_CFM_REQ_EVT:
        // No numeric comparison UI on this bench. Never auto-approve a code.
        esp_bt_gap_ssp_confirm_reply(p->cfm_req.bda, false);
        break;
    default: break;
    }
}

static void a2dp(esp_a2d_cb_event_t event, esp_a2d_cb_param_t *p)
{
    Event e = {0};
    switch (event) {
    case ESP_A2D_PROF_STATE_EVT:
        e.kind = READY;
        e.a = p->a2d_prof_stat.init_state == ESP_A2D_INIT_SUCCESS;
        break;
    case ESP_A2D_CONNECTION_STATE_EVT:
        e.kind = LINK;
        e.a = p->conn_stat.state;
        if (e.a == ESP_A2D_CONNECTION_STATE_DISCONNECTED) e.b = p->conn_stat.disc_rsn;
        memcpy(e.addr, p->conn_stat.remote_bda, sizeof e.addr);
        if (e.a == ESP_A2D_CONNECTION_STATE_DISCONNECTED)
            atomic_store(&player.state, CANCELLED);
        break;
    case ESP_A2D_AUDIO_STATE_EVT:
        e.kind = AUDIO;
        e.a = p->audio_stat.state == ESP_A2D_AUDIO_STATE_STARTED;
        if (!e.a) atomic_store(&player.state, CANCELLED);
        break;
    case ESP_A2D_MEDIA_CTRL_ACK_EVT:
        e.kind = ACK;
        e.a = p->media_ctrl_stat.cmd;
        e.b = p->media_ctrl_stat.status;
        break;
    default: return;
    }
    post(&e);
}

static int32_t pcm(uint8_t *dst, int32_t bytes)
{
    return player_read(&player, dst, bytes);
}

static void silence(void)
{
    play = false;
    deadline = suspend_at = 0;
    atomic_store(&player.state, QUIET);
}

static void cancel(void)
{
    silence();
    selected = false;
    retry = (retry_t){0};
    if (linked || dialing) {
        ESP_ERROR_CHECK_WITHOUT_ABORT(esp_a2d_source_disconnect(target));
        // A cancelled pending connect may never emit DISCONNECTED.
        dialing = false;
    }
}

static void schedule(int64_t now)
{
    if (selected && retry_schedule(&retry, now)) {
        ESP_LOGI(TAG, "reconnect %u/3", retry.attempts);
    } else {
        retry = (retry_t){0};
        selected = false;
    }
}

static void connect_selected(int64_t now)
{
    retry.at = 0;
    if (!selected || linked || dialing || scanning) return;
    esp_err_t err = esp_a2d_source_connect(target);
    if (err == ESP_OK) {
        dialing = true;
        deadline = now + 20000000;
    } else {
        ESP_LOGW(TAG, "connect %s", esp_err_to_name(err));
        schedule(now);
    }
}

static void begin_clip(void)
{
    rate = plus2_sbc_format(&channels);
    if (!rate) {
        ESP_LOGW(TAG, "SBC format unavailable");
        silence();
        ESP_ERROR_CHECK_WITHOUT_ABORT(esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_SUSPEND));
        return;
    }
    ESP_LOGI(TAG, "SBC PCM %u Hz x %u", rate, channels);
    atomic_store(&player.state, FLUSH_REQUEST);
}

static void handle(Event *e, int64_t now)
{
    switch (e->kind) {
    case READY:
        ready = e->a;
        ESP_LOGI(TAG, "ready=%u | s scan | 0-9 connect | p play | x disconnect | m memory", ready);
        break;
    case FOUND:
        if (!scanning || count >= 10) break;
        for (unsigned i=0; i<count; ++i)
            if (!memcmp(peers[i], e->addr, sizeof target)) return;
        memcpy(peers[count], e->addr, sizeof target);
        ESP_LOGI(TAG, "%u %s [%02x%02x]", count++, e->name, e->addr[4], e->addr[5]);
        break;
    case SCAN_END:
        scanning = false;
        ESP_LOGI(TAG, "scan done, named devices=%u", count);
        break;
    case AUTH:
        ESP_LOGI(TAG, "SSP status=%u", e->a);
        if (e->a != ESP_BT_STATUS_SUCCESS) cancel();
        break;
    case LINK:
        if (memcmp(target, e->addr, sizeof target)) {
            if (e->a == ESP_A2D_CONNECTION_STATE_CONNECTED)
                ESP_ERROR_CHECK_WITHOUT_ABORT(esp_a2d_source_disconnect(e->addr));
            break;
        }
        ESP_LOGI(TAG, "link=%u", e->a);
        if (e->a == ESP_A2D_CONNECTION_STATE_CONNECTED) {
            dialing = false;
            linked = true;
            deadline = 0;
            if (!selected) { cancel(); break; }
            retry = (retry_t){.enabled = true};
        } else if (e->a == ESP_A2D_CONNECTION_STATE_DISCONNECTED) {
            bool reconnect = dialing || e->b == ESP_A2D_DISC_RSN_ABNORMAL;
            linked = started = dialing = false;
            silence();
            if (!reconnect) retry = (retry_t){0};
            schedule(now);
        }
        break;
    case AUDIO:
        started = e->a && linked && selected;
        if (!started) silence();
        else if (play && atomic_load(&player.state) == QUIET) begin_clip();
        break;
    case ACK:
        if (e->b != ESP_A2D_MEDIA_CTRL_ACK_SUCCESS) {
            ESP_LOGW(TAG, "media cmd=%u status=%u", e->a, e->b);
            silence();
        } else if (play && e->a == ESP_A2D_MEDIA_CTRL_CHECK_SRC_RDY) {
            if (esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_START) != ESP_OK) silence();
        }
        break;
    }
}

static unsigned phase(void)
{
    if (!ready) return WM_BOOT;
    if (scanning) return WM_SCAN;
    if (dialing || retry.at) return WM_TRANSFER;
    if (play && started) return WM_SPEAK;
    if (linked) return WM_CALL_OTHER;
    return WM_IDLE;
}

static void command(int key, int64_t now)
{
    if (key == 'm') observe(phase(), linked, play && started, true);
    if (key == 'x') {
        if (scanning) ESP_ERROR_CHECK_WITHOUT_ABORT(esp_bt_gap_cancel_discovery());
        cancel();
    }
    if (!ready || scanning || dialing || retry.at) return;
    if (key == 's' && !linked && !selected) {
        count = 0;
        scanning = esp_bt_gap_start_discovery(ESP_BT_INQ_MODE_GENERAL_INQUIRY, 6, 0) == ESP_OK;
    }
    if (key >= '0' && key <= '9' && !linked && !selected && (unsigned)(key-'0') < count) {
        memcpy(target, peers[key-'0'], sizeof target);
        selected = true;
        retry = (retry_t){0};
        connect_selected(now);
    }
    if (key == 'p' && linked && selected && !play && !suspend_at) {
        play = true;
        deadline = now + 10000000;
        if (started) begin_clip();
        else if (esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_CHECK_SRC_RDY) != ESP_OK) silence();
    }
}

static void service(int64_t now)
{
    if (retry.at && now >= retry.at) connect_selected(now);
    if (deadline && now >= deadline) {
        ESP_LOGW(TAG, "media or connection timeout");
        cancel();
    }
    if (play && started) {
        player_feed(&player, clip, clip_end - clip, rate, channels);
        unsigned state = atomic_load(&player.state);
        if (state == DRAINED) {
            ESP_LOGI(TAG, "clip delivered to SBC, short reads=%u", player.underruns);
            silence();
            suspend_at = now + 350000;
        } else if (state == CANCELLED) silence();
    }
    if (suspend_at && now >= suspend_at) {
        suspend_at = 0;
        ESP_ERROR_CHECK_WITHOUT_ABORT(esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_SUSPEND));
    }
    observe(phase(), linked, play && started, false);
}

void app_main(void)
{
    ESP_ERROR_CHECK(gpio_set_direction(GPIO_NUM_4, GPIO_MODE_OUTPUT));
    ESP_ERROR_CHECK(gpio_set_level(GPIO_NUM_4, 1));
    observe(WM_BOOT, false, false, true);
#define TRY(expr) do { esp_err_t rc = (expr); if (rc != ESP_OK) { \
    ESP_LOGE(TAG, "%s failed (%s)", #expr, esp_err_to_name(rc)); \
    observe(WM_ERROR, false, false, true); return; } } while (0)
    TRY(nvs_flash_init()); // No automatic NVS erase, even on failure.
    TRY(esp_netif_init());
    TRY(esp_event_loop_create_default());
    if (!esp_netif_create_default_wifi_sta()) return;
    wifi_init_config_t wifi = WIFI_INIT_CONFIG_DEFAULT();
    wifi.nvs_enable = 0;
    TRY(esp_wifi_init(&wifi));
    TRY(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    TRY(esp_wifi_set_mode(WIFI_MODE_STA));
    TRY(esp_wifi_start()); // Driver budget only. No user Wi-Fi credentials.
    observe(WM_BOOT, false, false, true);
    events = xQueueCreate(16, sizeof(Event));
    if (!events) { ESP_LOGE(TAG, "event queue unavailable"); return; }
    esp_bt_controller_config_t cfg = BT_CONTROLLER_INIT_CONFIG_DEFAULT();
    TRY(esp_bt_controller_init(&cfg));
    TRY(esp_bt_controller_enable(ESP_BT_MODE_BTDM));
    observe(WM_BOOT, false, false, true);
    esp_bluedroid_config_t host = BT_BLUEDROID_INIT_CONFIG_DEFAULT();
    TRY(esp_bluedroid_init_with_cfg(&host));
    TRY(esp_bluedroid_enable());
    TRY(esp_bt_gap_set_device_name("Plus2-M"));
    TRY(esp_bt_gap_register_callback(gap));
    TRY(esp_bt_gap_set_scan_mode(ESP_BT_NON_CONNECTABLE, ESP_BT_NON_DISCOVERABLE));
    uint8_t io = ESP_BT_IO_CAP_NONE;
    TRY(esp_bt_gap_set_security_param(ESP_BT_SP_IOCAP_MODE, &io, sizeof io));
    TRY(esp_a2d_register_callback(a2dp));
    TRY(esp_a2d_source_init());
    TRY(esp_a2d_source_register_data_callback(pcm));
#undef TRY
    for (;;) {
        int64_t now = esp_timer_get_time();
        Event e;
        while (xQueueReceive(events, &e, 0)) handle(&e, now);
        if (atomic_exchange(&overflow, false)) {
            ESP_LOGE(TAG, "control event lost");
            cancel();
        }
        uint8_t key;
        if (read(STDIN_FILENO, &key, 1) == 1) command(key, now);
        service(now);
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}
