// Host replay of the HFP Audio Gateway state machine, no radio.
// Build: cc -std=c11 -Ihost_stubs -I. -DHFP_SOURCE='"plus2_hfp.c"' test_hfp_state.c
// Each scenario prints PASS/FAIL so the original and fixed sources can be compared.
#include <stdio.h>
#include <stdlib.h>
#include "esp_hf_ag_api.h"

int64_t host_now_us;
esp_hf_cb_t host_cb;
unsigned host_slc_connects, host_slc_disconnects, host_sco_connects, host_sco_disconnects, host_ciev_call;

#ifndef HFP_SOURCE
#define HFP_SOURCE "plus2_hfp.c"
#endif
#include HFP_SOURCE

static uint8_t shokz[6] = {0x20, 0x74, 0xcf, 0x11, 0x22, 0x33};
static int failures;

#define CHECK(cond, what) do { if (!(cond)) { printf("  FAIL %s (line %d)\n", what, __LINE__); failures++; ok = 0; } } while (0)

static void slc_event(esp_hf_connection_state_t st)
{
    esp_hf_cb_param_t p = {0};
    memcpy(p.conn_stat.remote_bda, shokz, 6);
    p.conn_stat.state = st;
    host_cb(ESP_HF_CONNECTION_STATE_EVT, &p);
}

static void sco_event(esp_hf_audio_state_t st)
{
    esp_hf_cb_param_t p = {0};
    memcpy(p.audio_stat.remote_addr, shokz, 6);
    p.audio_stat.state = st;
    host_cb(ESP_HF_AUDIO_STATE_EVT, &p);
}

static void reset(void)
{
    plus2_hfp_call(false);
    for (int i = 0; i < 3; i++) plus2_hfp_tick();
    plus2_hfp_cancel();
    slc_event(ESP_HF_CONNECTION_STATE_DISCONNECTED);
    sco_event(ESP_HF_AUDIO_STATE_DISCONNECTED);
    plus2_hfp_tick();
    host_slc_connects = host_slc_disconnects = host_sco_connects = host_sco_disconnects = 0;
    host_now_us += 60000000;
}

// Headset linked, call active, mSBC audio up.
static void live_call(void)
{
    plus2_hfp_select(shokz);
    slc_event(ESP_HF_CONNECTION_STATE_SLC_CONNECTED);
    plus2_hfp_call(true);
    plus2_hfp_tick();
    sco_event(ESP_HF_AUDIO_STATE_CONNECTED_MSBC);
}

static void scenario_happy(void)
{
    int ok = 1;
    reset();
    live_call();
    CHECK(plus2_hfp_busy(), "call active");
    CHECK(rate == 16000, "mSBC 16 kHz");
    CHECK(host_sco_connects == 1, "one SCO request");
    int16_t pcm[160];
    CHECK(plus2_hfp_read(pcm, 160), "read routed to headset");
    plus2_hfp_call(false);
    plus2_hfp_tick();
    CHECK(!plus2_hfp_read(pcm, 160), "local mic after hang-up");
    CHECK(host_sco_disconnects >= 1, "SCO closed at hang-up");
    printf("%s happy path: SLC, SCO mSBC, hang-up\n", ok ? "PASS" : "FAIL");
}

// SCO drops for a few seconds while the SLC stays up (headset out of range briefly).
static void scenario_sco_drop(void)
{
    int ok = 1;
    reset();
    live_call();
    host_now_us += 10000000; // 10 s into the call
    sco_event(ESP_HF_AUDIO_STATE_DISCONNECTED);
    plus2_hfp_tick();
    CHECK(enabled && slc, "SLC kept after SCO loss");
    CHECK(host_sco_connects == 2, "SCO retried once");
    sco_event(ESP_HF_AUDIO_STATE_CONNECTED_MSBC);
    CHECK(rate == 16000, "audio back in the same call");
    printf("%s SCO loss mid-call is retried instead of tearing down the SLC\n", ok ? "PASS" : "FAIL");
}

// Retries are bounded: after three failed SCO recoveries the 8 s guard ends headset input.
static void scenario_sco_exhausted(void)
{
    int ok = 1;
    reset();
    live_call();
    for (int i = 0; i < 4; i++) {
        host_now_us += 1000000;
        sco_event(ESP_HF_AUDIO_STATE_DISCONNECTED);
        plus2_hfp_tick();
        if (i < 3) sco_event(ESP_HF_AUDIO_STATE_CONNECTED_MSBC);
    }
    unsigned requests = host_sco_connects;
    host_now_us += 9000000;
    plus2_hfp_tick();
    CHECK(requests <= 4, "at most 1 + 3 SCO requests");
    CHECK(!enabled, "gives up after the guard");
    printf("%s SCO retries bounded to 3, then the 8 s guard (requests=%u)\n", ok ? "PASS" : "FAIL", requests);
}

// Issue #2: SLC lost during an active call, route layer reselects the headset.
static void scenario_slc_resume(void)
{
    int ok = 1;
    reset();
    live_call();
    sco_event(ESP_HF_AUDIO_STATE_DISCONNECTED);
    slc_event(ESP_HF_CONNECTION_STATE_DISCONNECTED);
    plus2_hfp_tick();
    CHECK(plus2_hfp_busy(), "call still owned by the voice task");
    int16_t pcm[160] = {1};
    CHECK(plus2_hfp_read(pcm, 160) && pcm[0] == 0, "silence, never the local mic");
    unsigned before = host_slc_connects;
    plus2_hfp_select(shokz); // what plus2_route.py does after the A2DP reconnect
    CHECK(host_slc_connects == before + 1, "reselect accepted during the call");
    slc_event(ESP_HF_CONNECTION_STATE_SLC_CONNECTED);
    plus2_hfp_tick();
    sco_event(ESP_HF_AUDIO_STATE_CONNECTED_MSBC);
    CHECK(rate == 16000, "headset audio resumed in the same call");
    printf("%s SLC loss during a call, reselect and resume (issue #2)\n", ok ? "PASS" : "FAIL");
}

// Safety: no audio from a foreign peer, no capture outside a call.
static void scenario_guards(void)
{
    int ok = 1;
    reset();
    plus2_hfp_select(shokz);
    slc_event(ESP_HF_CONNECTION_STATE_SLC_CONNECTED);
    sco_event(ESP_HF_AUDIO_STATE_CONNECTED_MSBC);
    CHECK(rate == 0 && host_sco_disconnects == 1, "SCO refused without a call");
    esp_hf_cb_param_t p = {0};
    p.conn_stat.remote_bda[0] = 0x99;
    p.conn_stat.state = ESP_HF_CONNECTION_STATE_SLC_CONNECTED;
    host_cb(ESP_HF_CONNECTION_STATE_EVT, &p);
    CHECK(host_slc_disconnects == 1, "foreign SLC dropped");
    plus2_hfp_select(shokz);
    CHECK(host_slc_connects == 1, "no duplicate select while linked");
    printf("%s guards: no SCO outside a call, foreign peer refused, no double select\n", ok ? "PASS" : "FAIL");
}

int main(void)
{
#ifdef HAS_ROUTE
    plus2_route_set(ROUTE_HFP); // M4.4+: the route layer owns call input
#endif
    plus2_hfp_init();
    scenario_happy();
    scenario_sco_drop();
    scenario_sco_exhausted();
    scenario_slc_resume();
    scenario_guards();
    printf("%d failure(s)\n", failures);
    return failures ? 1 : 0;
}
