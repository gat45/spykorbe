// Plus2 M3-BT. Outgoing Muse playback only. Internal PDM mic stays active.
#include <stdbool.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "esp_bt.h"
#include "esp_bt_main.h"
#include "esp_gap_bt_api.h"
#include "esp_a2dp_api.h"


#include "retry.h"

#include "headset.h"
#include "plus2_hfp.h"
#include "voice.h"
#include "esp_timer.h"
#include "esp_log.h"
#include "esp_attr.h"
#include "esp_heap_caps.h"
extern unsigned plus2_sbc_format(unsigned *channels);
static EXT_RAM_BSS_ATTR int16_t mono[VOICE_CAPACITY];
static voice_t stream = {.mono=mono};
static atomic_uint format, rejected, received;
static atomic_bool discard;
static QueueHandle_t commands;
static bool starting;
static atomic_bool radio_failed;
static const char *TAG = "headset";
static void observe(unsigned stage, bool link, bool audio, bool report) {
    ESP_LOGI(TAG,"stage=%u link=%u audio=%u pcm=%u dropped=%u free=%u block=%u psram=%u",
        stage,link,audio,atomic_load(&received),atomic_load(&rejected),
        (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT),
        (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT),
        (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
}
static QueueHandle_t events;
static atomic_bool overflow;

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
static int64_t deadline;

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
            if (e.name[0]) break;
        }
        post(&e);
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
        memcpy(e.addr, p->auth_cmpl.bda, sizeof e.addr);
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

void headset_flush(void) { plus2_hfp_flush(); atomic_store(&discard,true); }

static void headset_stop(void) { atomic_store(&format,0); atomic_store(&discard,true); }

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
        // target only changes while no headset is linked.
        if (e.a == ESP_A2D_CONNECTION_STATE_DISCONNECTED && !memcmp(e.addr, target, sizeof target))
            headset_stop();
        break;
    case ESP_A2D_AUDIO_STATE_EVT:
        e.kind = AUDIO;
        e.a = p->audio_stat.state == ESP_A2D_AUDIO_STATE_STARTED;
        memcpy(e.addr, p->audio_stat.remote_bda, sizeof e.addr);
        if (!e.a && !memcmp(e.addr, target, sizeof target)) headset_stop();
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
    unsigned f=atomic_load(&format);
    if(bytes==-1 || atomic_exchange(&discard,false) || !f) {
        voice_flush(&stream);
        if(!dst || bytes<=0) return 0;
        memset(dst,0,bytes);
    } else {
        if(!dst || bytes<=0) return 0;
        voice_pull(&stream,dst,bytes,f>>2,f&3);
    }
    return bytes;
}

bool headset_write(const int16_t *src, size_t count, int volume)
{
    if(plus2_hfp_write(src,count,volume)) return true;
    if(!atomic_load(&format)) return plus2_route_get()!=ROUTE_LOCAL;
    if(volume<=0) { atomic_store(&discard,true); return true; }
    if(volume>100) volume=100;
    int16_t block[64];
    while(count) {
        unsigned n=count>64?64:count;
        for(unsigned i=0;i<n;i++) block[i]=(int32_t)src[i]*volume/100;
        unsigned written=voice_push(&stream,block,n);
        atomic_fetch_add(&received,written);
        atomic_fetch_add(&rejected,n-written);
        src+=n;
        count-=n;
    }
    return true;
}

static void silence(void)
{
    play = false;
    deadline = 0;
    headset_stop();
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

static void begin_stream(void)
{
    rate = plus2_sbc_format(&channels);
    if (!rate) {
        ESP_LOGW(TAG, "SBC format unavailable");
        silence();
        ESP_ERROR_CHECK_WITHOUT_ABORT(esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_SUSPEND));
        return;
    }
    ESP_LOGI(TAG, "SBC PCM %u Hz x %u", rate, channels);
    deadline=0;
    atomic_store(&discard,true);
    atomic_store(&format,(rate<<2)|channels);
}

static bool restore_route;
static void command(int key, int64_t now);
static void handle(Event *e, int64_t now)
{
    switch (e->kind) {
    case READY:
        ready = e->a;
        ESP_LOGI(TAG, "ready=%u | b stored | s scan | 0-9 connect | h headset mic | p A2DP | x disconnect | m memory", ready);
        break;
    case FOUND:
        if (!scanning) break;
        for (unsigned i=0; i<count; ++i)
            if (!memcmp(peers[i], e->addr, sizeof target)) {
                if(e->name[0]) ESP_LOGI(TAG,"%u %s [%02x%02x]",i,e->name,e->addr[4],e->addr[5]);
                return;
            }
        if (count>=10) break;
        if(!e->name[0]) strcpy(e->name,"(unnamed)");
        memcpy(peers[count], e->addr, sizeof target);
        ESP_LOGI(TAG, "%u %s [%02x%02x]", count, e->name, e->addr[4], e->addr[5]);
        count++;
        break;
    case SCAN_END:
        scanning = false;
        ESP_LOGI(TAG, "scan done, devices=%u", count);
        break;
    case AUTH:
        ESP_LOGI(TAG, "SSP status=%u", e->a);
        // Only the selected headset may end this session.
        if (e->a != ESP_BT_STATUS_SUCCESS && selected && !memcmp(target, e->addr, sizeof target))
            cancel();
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
            if (restore_route) {
                restore_route=false;
                if (plus2_route_get()==ROUTE_HFP) plus2_hfp_select(target);
                else if (plus2_route_get()==ROUTE_MUSIC) command('p',now);
            }
        } else if (e->a == ESP_A2D_CONNECTION_STATE_DISCONNECTED) {
            ESP_LOGI(TAG,"disconnect reason=%u",e->b);
            restore_route=selected && retry.enabled && plus2_route_get()!=ROUTE_LOCAL;
            bool reconnect = dialing || e->b == ESP_A2D_DISC_RSN_ABNORMAL;
            plus2_hfp_cancel();
            linked = started = dialing = false;
            silence();
            if (!reconnect) retry = (retry_t){0};
            schedule(now);
        }
        break;
    case AUDIO:
        if (memcmp(target, e->addr, sizeof target)) break;
        started = e->a && linked && selected;
        if (!started) silence();
        else if (play && !atomic_load(&format)) begin_stream();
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

static unsigned phase(void) { return started ? 4 : linked ? 3 : dialing ? 2 : scanning ? 1 : 0; }

static void command(int key, int64_t now)
{
    if (key == 'm') plus2_hfp_stats();
    if(key=='h') {
        if(selected && linked && !play && !started) {
            plus2_route_set(ROUTE_HFP);
            plus2_hfp_select(target);
        }
        else ESP_LOGW(TAG,"connect headset first, without A2DP playback");
    }
    if (key=='x') {
        plus2_route_set(ROUTE_LOCAL);
        plus2_hfp_cancel();
    }
    if (key=='m') ESP_LOGI(TAG,"route=%u selected=%u retries=%u",plus2_route_get(),selected,retry.attempts);
    if (key == 'm') observe(phase(), linked, play && started, true);
    if (key == 'x') {
        if (scanning) ESP_ERROR_CHECK_WITHOUT_ABORT(esp_bt_gap_cancel_discovery());
        cancel();
    }
    if (!ready || scanning || dialing || retry.at) return;
    if (key == 'b' && !linked && !selected) {
        count=0;
        int available=esp_bt_gap_get_bond_device_num();
        if (available<=0) { ESP_LOGI(TAG,"no stored classic peers"); return; }
        int n=available>10?10:available;
        if (esp_bt_gap_get_bond_device_list(&n,peers)!=ESP_OK || n<1 || n>10) {
            ESP_LOGW(TAG,"cannot read classic peers"); return;
        }
        count=n;
        for (unsigned i=0;i<count;++i)
            ESP_LOGI(TAG,"%u stored [%02x%02x]",i,peers[i][4],peers[i][5]);
        return;
    }
    if (key == 's' && !linked && !selected) {
        count = 0;
        scanning = esp_bt_gap_start_discovery(ESP_BT_INQ_MODE_GENERAL_INQUIRY, 6, 0) == ESP_OK;
    }
    if (key >= '0' && key <= '9' && !linked && !selected && (unsigned)(key-'0') < count) {
        restore_route=false;
        memcpy(target, peers[key-'0'], sizeof target);
        selected = true;
        retry = (retry_t){0};
        connect_selected(now);
    }
    if (key == 'p' && plus2_hfp_busy()) return;
    if (key == 'p') plus2_hfp_cancel();
    if (key == 'p' && linked && selected && !play) {
        plus2_route_set(ROUTE_MUSIC);
        play = true;
        deadline = now + 10000000;
        if (started) begin_stream();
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
}

static void radio_task(void *arg)
{
#define TRY(expr) do { esp_err_t rc = (expr); if (rc != ESP_OK) { \
    ESP_LOGE(TAG, "%s failed (%s)", #expr, esp_err_to_name(rc)); \
    observe(5, false, false, true); atomic_store(&radio_failed, true); \
    vTaskDelete(NULL); return; } } while (0)
    observe(0,false,false,true);
    events = xQueueCreate(16, sizeof(Event));
    if (!events) {
        ESP_LOGE(TAG, "event queue unavailable");
        atomic_store(&radio_failed, true);
        vTaskDelete(NULL);
        return;
    }
    esp_bt_controller_config_t cfg = BT_CONTROLLER_INIT_CONFIG_DEFAULT();
    TRY(esp_bt_controller_mem_release(ESP_BT_MODE_BLE));
    TRY(esp_bt_controller_init(&cfg));
    TRY(esp_bt_controller_enable(ESP_BT_MODE_CLASSIC_BT));
    observe(0, false, false, true);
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
    TRY(plus2_hfp_init());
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
        if (xQueueReceive(commands,&key,0)) command(key, now);
        service(now);
        plus2_hfp_tick();
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

void headset_command(char key)
{
    if(!starting && (key=='s' || key=='b')) {
        commands=xQueueCreate(4,1);
        if(!commands || xTaskCreate(radio_task,"headphones",4096,NULL,3,NULL)!=pdPASS) {
            if(commands) vQueueDelete(commands);
            commands=NULL;
            ESP_LOGE(TAG,"headset task unavailable");
            return;
        }
        starting=true;
        ESP_LOGI(TAG,"wait for ready then repeat scan");
        return;
    }
    if(atomic_load(&radio_failed)) { ESP_LOGE(TAG,"Bluetooth start failed, restart the device"); return; }
    if(!commands || !xQueueSend(commands,&key,0)) ESP_LOGW(TAG,"not ready");
}

bool headset_active(void) { return plus2_hfp_busy() || atomic_load(&format)!=0; }
