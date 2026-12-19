"""Exercise SDK Phone setup, Link advertising policy and timeouts with a fake clock."""
from pathlib import Path
import subprocess, sys, tempfile

sdk = Path(sys.argv[1])
m = sdk / "components/muse"
ble = (m/"muse_ble.c").read_text()
link = (sdk/"main/ble_server.c").read_text()

def function(src, name):
    i=src.index(name)
    return src[i:src.index("\n}", i)+2] + "\n"

code = """
#include <assert.h>
#include <stddef.h>
#include "muse_ble_gate.h"
#define ESP_LOGI(...)
static int64_t now=100;
static int64_t esp_timer_get_time(void){return now;}
static volatile int64_t s_window_until_us;
static bool on, done, s_companion_advertising;
static bool s_advertising_enabled=true;
static bool muse_settings_ble_on(void){return on;}
static void muse_settings_set_ble_on(bool value){
    on=s_companion_advertising=value;
    if(!value) s_window_until_us=0;
}
typedef int ble_companion_t;
static const ble_companion_t *advertised_companion(void){return NULL;}
static bool config_setup_unset(void){return !done;}
static bool bench_setup_adv(void){return false;}
"""
for name in ("void muse_ble_open_setup_window(", "bool muse_ble_setup_window_open(",
             "void muse_ble_phone_setup("):
    code+=function(ble,name)
code+=function(link,"static bool advertising_wanted(")
code+="""
int main(void){
    bool link=false;
    const ble_companion_t *other=NULL;
    assert(!on && advertising_wanted(&link,&other) && link);
    assert(muse_ble_gate_allows("wifi.connect",done,false,now,s_window_until_us));
    assert(!muse_ble_gate_link_ok(true,false,true));
    muse_ble_phone_setup(true);
    assert(advertising_wanted(&link,&other) && link);
    done=true;
    now+=MUSE_BLE_SETUP_WINDOW_US-1;
    assert(muse_ble_setup_window_open());
    assert(muse_ble_gate_allows("wifi.connect",done,false,now,s_window_until_us));
    now++;
    assert(on && !muse_ble_setup_window_open());
    assert(!muse_ble_gate_allows("wifi.connect",done,false,now,s_window_until_us));
    muse_ble_phone_setup(false);
    assert(!advertising_wanted(&link,&other));
    done=false;
    assert(advertising_wanted(&link,&other) && link);
}
"""
with tempfile.TemporaryDirectory() as work:
    exe=Path(work)/'phone'
    subprocess.run(['gcc','-std=c11','-Wall','-Werror','-I',m,m/'muse_ble_gate.c',
                    '-x','c','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
print("Phone setup: unpaired Link OFF/ON, settings gate and expiry OK")
