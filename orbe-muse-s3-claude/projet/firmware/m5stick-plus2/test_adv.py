"""Mock the one-slot NimBLE failure callback and subsequent host event."""
from pathlib import Path
import tempfile, subprocess, sys
p=Path(sys.argv[1])/"main/ble_server.c"
s=p.read_text()
assert s.count("orb_adv_failed(event->connect.status);")==1
code="""
#include <stdbool.h>
#include <stddef.h>
#include <assert.h>
#define BLE_HS_EAGAIN 1
#define BLE_HS_CONN_HANDLE_NONE 65535
#define ESP_LOGI(...)
static bool s_shutting_down, s_advertising_active, busy=true, s_synced=true;
static unsigned s_conn_handle=BLE_HS_CONN_HANDLE_NONE, attempts, failures;
struct ble_npl_event { void (*fn)(struct ble_npl_event *); };
static struct ble_npl_event *queued;
#define nimble_port_get_dflt_eventq() NULL
#define ble_npl_event_init(ev,cb,arg) ((ev)->fn=(cb))
#define ble_npl_event_deinit(ev) ((ev)->fn=NULL)
#define ble_npl_eventq_put(q,ev) do {assert(!queued); queued=ev;} while(0)
static void start_advertising(void){
    attempts++;
    if(busy) failures++;
    else s_advertising_active=true;
}
static void run(void){
    struct ble_npl_event *e=queued; queued=NULL;
    assert(e && e->fn); e->fn(e);
}
"""+s[s.index("static struct ble_npl_event orb_adv_event;"):s.index("// End Plus2 deferred advertising.")]+"""
int main(void){
    start_advertising(); // old synchronous path, slot still occupied
    assert(failures==1 && !s_advertising_active);
    for(int i=0;i<1000;i++){
        busy=true;
        orb_adv_failed(1); orb_adv_failed(1);
        assert(!s_advertising_active && queued);
        busy=false; run();
        assert(s_advertising_active && !queued && !orb_adv_pending);
        s_advertising_active=false;
    }
    assert(attempts==1001 && failures==1);
    orb_adv_failed(1); s_shutting_down=true; run(); s_shutting_down=false;
    orb_adv_failed(1); s_synced=false; run(); s_synced=true;
    orb_adv_failed(1); s_conn_handle=0; run(); s_conn_handle=BLE_HS_CONN_HANDLE_NONE;
    orb_adv_failed(1); s_advertising_active=true; run(); s_advertising_active=false;
    assert(attempts==1001);
    orb_adv_failed(42); assert(attempts==1002 && !queued);
}
"""
with tempfile.TemporaryDirectory() as work:
    exe=Path(work)/'adv'
    subprocess.run(['gcc','-std=c11','-Wall','-Werror','-fsanitize=undefined',
                    '-x','c','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
print("GAP mock OK: 1000 releases, duplicate events, shutdown, sync, active and occupied guards")
