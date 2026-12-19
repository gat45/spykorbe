"""M2.1 only. Apply to a disposable M2 SDK after diagnostic_overlay.py."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/"main/ble_server.c"
s=p.read_text()
def edit(old,new):
    global s
    if s.count(old)!=1:
        raise ValueError(f"Unexpected BLE source: {old[:64]}")
    s=s.replace(old,new)

mark="static void start_advertising(void);"
edit(mark,mark+"""
// NimBLE 6330413: ble_gap_conn_broken emits EAGAIN before deleting
// the only available connection. Retry on the next host queue turn.
static struct ble_npl_event orb_adv_event;
static bool orb_adv_pending;
static void orb_adv_resume(struct ble_npl_event *ev) {
    ble_npl_event_deinit(ev);
    orb_adv_pending=false;
    if (!s_synced || s_shutting_down || s_advertising_active ||
        s_conn_handle!=BLE_HS_CONN_HANDLE_NONE) return;
    ESP_LOGI(TAG,"orb_ble retry after release");
    start_advertising(); // Rechecks setup policy, quiet mode and pause.
}
static void orb_adv_failed(int status) {
    if (s_shutting_down || orb_adv_pending) return;
    if (status!=BLE_HS_EAGAIN) {
        start_advertising();
        return;
    }
    orb_adv_pending=true;
    ble_npl_event_init(&orb_adv_event,orb_adv_resume,NULL);
    ble_npl_eventq_put(nimble_port_get_dflt_eventq(),&orb_adv_event);
}
// End Plus2 deferred advertising.
""")
mark='                ESP_LOGI(TAG, "connect failed status=%d", event->connect.status);'
edit(mark+'\n                if (!s_shutting_down) start_advertising();',
     mark+'\n                orb_adv_failed(event->connect.status);')
p.write_text(s)
