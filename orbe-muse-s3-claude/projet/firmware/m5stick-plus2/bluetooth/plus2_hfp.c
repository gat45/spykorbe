// Plus2 is the HFP Audio Gateway. The headset is the Hands-Free unit.
// Never accept headset speech outside a user-started Muse live call.
#include "plus2_hfp.h"
#include "hf_pcm.h"
#include "esp_hf_ag_api.h"
#include "esp_attr.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "muse_state.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG="orbe_hfp";
static EXT_RAM_BSS_ATTR int16_t mic[HF_SAMPLES], ear[HF_SAMPLES];
static HfQueue rx={.pcm=mic}, tx={.pcm=ear};
static esp_bd_addr_t peer;
static atomic_bool enabled, slc, requested, capture, flush;
static atomic_uint rate, packets, consumed, speech, played;
static atomic_bool sco_lost;
static bool pending, closing;
static unsigned sco_retries;
static int64_t since;

void plus2_hfp_stats(void)
{
    ESP_LOGI(TAG,"armed=%u slc=%u call=%u Hz=%u packets=%u mic=%u active=%u tx=%u lost=%u/%u short=%u/%u",
        (unsigned)enabled,(unsigned)slc,(unsigned)requested,(unsigned)rate,
        (unsigned)packets,(unsigned)consumed,(unsigned)speech,(unsigned)played,
        (unsigned)rx.lost,(unsigned)tx.lost,(unsigned)rx.shortfall,(unsigned)tx.shortfall);
}

static void incoming(const uint8_t *buf,uint32_t bytes)
{
    unsigned hz=rate;
    if(!hz || !requested || !enabled || !buf || bytes%2) return;
    if(capture) {
        hf_push(&rx,buf,bytes/2,hz==8000?2:1,100);
        atomic_fetch_add(&packets,1);
    }
    esp_hf_ag_outgoing_data_ready();
}

static uint32_t outgoing(uint8_t *buf,uint32_t bytes)
{
    unsigned hz=rate;
    if(!buf || !bytes || bytes%2) return 0;
    if(!hz || !requested || !enabled || atomic_exchange(&flush,false)) {
        atomic_store(&tx.r,atomic_load(&tx.w));
        memset(buf,0,bytes);
    } else {
        unsigned n=hf_pop(&tx,buf,bytes/2,hz==8000?2:1);
        atomic_fetch_add(&played,n);
    }
    return bytes;
}

static void event(esp_hf_cb_event_t evt,esp_hf_cb_param_t *p)
{
    switch(evt) {
    case ESP_HF_CONNECTION_STATE_EVT:
        if(!enabled || memcmp(p->conn_stat.remote_bda,peer,sizeof peer)) {
            if(p->conn_stat.state==ESP_HF_CONNECTION_STATE_SLC_CONNECTED)
                esp_hf_ag_slc_disconnect(p->conn_stat.remote_bda);
            break;
        }
        slc=p->conn_stat.state==ESP_HF_CONNECTION_STATE_SLC_CONNECTED;
        if(p->conn_stat.state==ESP_HF_CONNECTION_STATE_DISCONNECTED) {
            capture=false;
            sco_lost=false;
            rate=0;
            enabled=false;
        }
        ESP_LOGI(TAG,"connection=%d",p->conn_stat.state);
        break;
    case ESP_HF_AUDIO_STATE_EVT: {
        unsigned s=p->audio_stat.state;
        if(s==ESP_HF_AUDIO_STATE_DISCONNECTED) {
            // A live call lost SCO but kept SLC: let the voice task retry.
            if(rate && requested && slc && enabled) sco_lost=true;
            rate=0;
            capture=false;
        }
        if(s==ESP_HF_AUDIO_STATE_CONNECTED || s==ESP_HF_AUDIO_STATE_CONNECTED_MSBC) {
            if(!requested || !slc || !enabled ||
               memcmp(p->audio_stat.remote_addr,peer,sizeof peer) ||
               esp_hf_ag_register_data_callback(incoming,outgoing)!=ESP_OK) {
                esp_hf_ag_audio_disconnect(p->audio_stat.remote_addr);
                break;
            }
            rate=s==ESP_HF_AUDIO_STATE_CONNECTED_MSBC?16000:8000;
        }
        ESP_LOGI(TAG,"audio=%u Hz=%u",s,(unsigned)rate);
        break;
    }
    case ESP_HF_CIND_RESPONSE_EVT: {
        int battery=muse_state_power().battery_pct;
        esp_hf_ag_cind_response(p->cind_rep.remote_addr,requested,0,1,0,0,
                                battery>0 ? (battery>100?5:battery/20) : 0,0);
        break;
    }
    case ESP_HF_IND_UPDATE_EVT:
        esp_hf_ag_ciev_report(p->ind_upd.remote_addr,ESP_HF_IND_TYPE_CALL,requested);
        break;
    case ESP_HF_COPS_RESPONSE_EVT:
        esp_hf_ag_cops_response(p->cops_rep.remote_addr,"Muse");
        break;
    case ESP_HF_CLCC_RESPONSE_EVT:
        esp_hf_ag_clcc_response(p->clcc_rep.remote_addr,0,0,0,0,0,"",ESP_HF_CALL_ADDR_TYPE_UNKNOWN);
        break;
    case ESP_HF_UNAT_RESPONSE_EVT:
        esp_hf_ag_unknown_at_send(p->unat_rep.remote_addr,NULL);
        break;
    default: break;
    }
}

esp_err_t plus2_hfp_init(void)
{
    esp_err_t e=esp_hf_ag_register_callback(event);
    return e==ESP_OK ? esp_hf_ag_init() : e;
}

void plus2_hfp_select(uint8_t *addr)
{
    // A call may outlive its link. Reselect only after the old SLC is gone.
    if(!addr || enabled || slc) return;
    memcpy(peer,addr,sizeof peer);
    enabled=true;
    esp_err_t e=esp_hf_ag_slc_connect(peer);
    if(e!=ESP_OK) enabled=false;
    ESP_LOGI(TAG,"control link request %s",esp_err_to_name(e));
}

void plus2_hfp_cancel(void)
{
    if(!atomic_exchange(&enabled,false)) return;
    capture=false;
    if(rate) esp_hf_ag_audio_disconnect(peer);
    esp_hf_ag_slc_disconnect(peer);
    slc=false;
    rate=0;
}

// Voice task owns the selection for an entire call, including failures.
void plus2_hfp_call(bool active)
{
    capture=false;
    flush=true;
    if(active) {
        atomic_store(&rx.r,atomic_load(&rx.w));
        requested=enabled && slc;
        ESP_LOGI(TAG,"call input=%s",requested?"headset":"local");
    } else {
        requested=false;
    }
}

bool plus2_hfp_busy(void) { return requested; }

void plus2_hfp_tick(void)
{
    if(!requested || !enabled || !slc) {
        if(pending && !closing) {
            closing=true;
            if(slc) {
                esp_hf_ag_ciev_report(peer,ESP_HF_IND_TYPE_CALL,0);
                esp_hf_ag_audio_disconnect(peer);
            }
            plus2_hfp_stats();
        }
        if(!rate) { pending=closing=false; sco_retries=0; sco_lost=false; }
        return;
    }
    if(!pending) {
        pending=true;
        since=esp_timer_get_time();
        esp_hf_ag_ciev_report(peer,ESP_HF_IND_TYPE_CALL,1);
        esp_err_t e=esp_hf_ag_audio_connect(peer);
        ESP_LOGI(TAG,"SCO request %s",esp_err_to_name(e));
    } else if(!rate && !closing && atomic_exchange(&sco_lost,false) && sco_retries<3) {
        sco_retries++;
        since=esp_timer_get_time();
        esp_err_t r=esp_hf_ag_audio_connect(peer);
        ESP_LOGW(TAG,"SCO lost, retry %u/3 %s",sco_retries,esp_err_to_name(r));
    } else if(!rate && esp_timer_get_time()-since>8000000 && !closing) {
        ESP_LOGW(TAG,"no SCO audio; microphone muted for this call");
        plus2_hfp_cancel();
    }
}

bool plus2_hfp_read(int16_t *samples,size_t frames)
{
    if(!requested) return false;
    // The local codec remains available for subsequent calls. Never mix sources.
    if(!enabled || !rate) {
        memset(samples,0,frames*2);
        vTaskDelay(pdMS_TO_TICKS(frames*1000/16000)+1);
        return true;
    }
    capture=true;
    int64_t end=esp_timer_get_time()+25000;
    while(HF_SAMPLES-hf_space(&rx)<frames && rate && esp_timer_get_time()<end)
        vTaskDelay(1);
    unsigned n=hf_pop(&rx,samples,frames,1);
    if(!rate || !enabled) { memset(samples,0,frames*2); return true; }
    atomic_fetch_add(&consumed,n);
    for(unsigned i=0;i<n;i++)
        if(samples[i]>256 || samples[i]<-256) { atomic_fetch_add(&speech,1); break; }
    return true;
}

bool plus2_hfp_write(const int16_t *samples,size_t frames,int volume)
{
    if(!requested) return false;
    if(!enabled || !rate || volume<=0) { flush=true; return true; }
    hf_push(&tx,samples,frames,1,(volume>100?100:volume)/4);
    return true;
}

void plus2_hfp_flush(void) { flush=true; }
