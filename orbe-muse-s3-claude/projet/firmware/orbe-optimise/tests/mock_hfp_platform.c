#include "mock_hfp_platform.h"

#include <stdio.h>
#include <string.h>

int64_t host_now_us;
unsigned host_slc_connects, host_slc_disconnects, host_sco_connects, host_sco_disconnects;
unsigned host_ciev_call, host_cind_calls, host_cops_calls, host_clcc_calls, host_unat_calls;
unsigned host_callback_registrations, host_outgoing_ready;
unsigned host_vra_calls, host_vra_last, host_nudge_calls;
unsigned mock_battery_pct = 80;
char mock_last_at[64];
int mock_last_cind_battery;
int mock_last_cind[7];
int mock_last_clcc[6];
int mock_clcc_seq[4][6];
unsigned mock_clcc_count;
unsigned mock_log_count;
char mock_logs[16][192];

static hfp_rx_cb_t g_rx;
static hfp_tx_cb_t g_tx;

static int op_slc_connect(void *ctx, const uint8_t addr[6]) {
    (void)ctx; (void)addr;
    host_slc_connects++;
    return 0;
}
static int op_slc_disconnect(void *ctx, const uint8_t addr[6]) {
    (void)ctx; (void)addr;
    host_slc_disconnects++;
    return 0;
}
static int op_audio_connect(void *ctx, const uint8_t addr[6]) {
    (void)ctx; (void)addr;
    host_sco_connects++;
    return 0;
}
static int op_audio_disconnect(void *ctx, const uint8_t addr[6]) {
    (void)ctx; (void)addr;
    host_sco_disconnects++;
    return 0;
}
static int op_register_data_callback(void *ctx, hfp_rx_cb_t rx, hfp_tx_cb_t tx) {
    (void)ctx;
    g_rx = rx;
    g_tx = tx;
    host_callback_registrations++;
    return 0;
}
static void op_outgoing_data_ready(void *ctx) {
    (void)ctx;
    host_outgoing_ready++;
}
static int op_ciev_report(void *ctx, const uint8_t addr[6], int type, int value) {
    (void)ctx; (void)addr;
    if (type == HFP_IND_TYPE_CALL) host_ciev_call = (unsigned)value;
    return 0;
}
static int op_cind_response(void *ctx, const uint8_t addr[6], int call, int call_setup, int ntk, int signal,
                            int roaming, int battery, int held) {
    (void)ctx; (void)addr;
    host_cind_calls++;
    mock_last_cind[0] = call;
    mock_last_cind[1] = call_setup;
    mock_last_cind[2] = ntk;
    mock_last_cind[3] = signal;
    mock_last_cind[4] = roaming;
    mock_last_cind[5] = battery;
    mock_last_cind[6] = held;
    mock_last_cind_battery = battery;
    return 0;
}
static int op_cops_response(void *ctx, const uint8_t addr[6], const char *name) {
    (void)ctx; (void)addr; (void)name;
    host_cops_calls++;
    return 0;
}
static int op_clcc_response(void *ctx, const uint8_t addr[6], int index, int dir, int status, int mode,
                            int mpty, const char *number, int type) {
    (void)ctx; (void)addr; (void)number;
    host_clcc_calls++;
    mock_clcc_count++;
    mock_last_clcc[0] = index;
    mock_last_clcc[1] = dir;
    mock_last_clcc[2] = status;
    mock_last_clcc[3] = mode;
    mock_last_clcc[4] = mpty;
    mock_last_clcc[5] = type;
    if (mock_clcc_count <= 4) {
        int *row = mock_clcc_seq[mock_clcc_count - 1];
        for (int i = 0; i < 6; i++) row[i] = mock_last_clcc[i];
    }
    return 0;
}
static int op_unknown_at(void *ctx, const uint8_t addr[6], const char *response) {
    (void)ctx; (void)addr;
    host_unat_calls++;
    snprintf(mock_last_at, sizeof mock_last_at, "%s", response ? response : "(null)");
    return 0;
}
static int op_vra_control(void *ctx, const uint8_t addr[6], int enable) {
    (void)ctx; (void)addr;
    host_vra_calls++;
    host_vra_last = (unsigned)enable;
    return 0;
}
static void op_nudge(void *ctx) {
    (void)ctx;
    host_nudge_calls++;
}
static int64_t op_now_us(void *ctx) {
    (void)ctx;
    return host_now_us;
}
static void op_delay_ms(void *ctx, unsigned ms) {
    (void)ctx;
    host_now_us += (int64_t)ms * 1000;
}
static void op_log(void *ctx, hfp_log_level_t level, const char *msg) {
    (void)ctx; (void)level;
    snprintf(mock_logs[mock_log_count % 16], sizeof mock_logs[0], "%s", msg);
    mock_log_count++;
}
static unsigned op_battery_pct(void *ctx) {
    (void)ctx;
    return mock_battery_pct;
}

static const hfp_platform_t g_platform = {
    .ctx = 0,
    .slc_connect = op_slc_connect,
    .slc_disconnect = op_slc_disconnect,
    .audio_connect = op_audio_connect,
    .audio_disconnect = op_audio_disconnect,
    .register_data_callback = op_register_data_callback,
    .outgoing_data_ready = op_outgoing_data_ready,
    .ciev_report = op_ciev_report,
    .cind_response = op_cind_response,
    .cops_response = op_cops_response,
    .clcc_response = op_clcc_response,
    .unknown_at = op_unknown_at,
    .vra_control = op_vra_control,
    .nudge = op_nudge,
    .now_us = op_now_us,
    .delay_ms = op_delay_ms,
    .log = op_log,
    .battery_pct = op_battery_pct,
};

const hfp_platform_t *mock_platform(void) { return &g_platform; }

void mock_reset_counters(void) {
    host_slc_connects = host_slc_disconnects = host_sco_connects = host_sco_disconnects = 0;
    host_ciev_call = host_cind_calls = host_cops_calls = host_clcc_calls = host_unat_calls = 0;
    host_callback_registrations = host_outgoing_ready = 0;
    host_vra_calls = host_vra_last = host_nudge_calls = 0;
    mock_clcc_count = 0;
    mock_log_count = 0;
    mock_last_at[0] = 0;
    mock_last_cind_battery = -1;
    for (int i = 0; i < 7; i++) mock_last_cind[i] = -1;
    for (int i = 0; i < 6; i++) {
        mock_last_clcc[i] = -1;
        for (int j = 0; j < 4; j++) mock_clcc_seq[j][i] = -1;
    }
}

void mock_slc_event(hfp_ag_t *ag, const uint8_t addr[6], hfp_slc_state_t state) {
    hfp_ag_slc_state(ag, addr, state);
}
void mock_sco_event(hfp_ag_t *ag, const uint8_t addr[6], hfp_audio_state_t state) {
    hfp_ag_audio_state(ag, addr, state);
}
void mock_incoming(const uint8_t *buf, uint32_t bytes) {
    if (g_rx) g_rx(buf, bytes);
}
uint32_t mock_outgoing(uint8_t *buf, uint32_t bytes) {
    return g_tx ? g_tx(buf, bytes) : 0;
}
