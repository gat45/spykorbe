"""M5 tout-en-un: M4.5 (A2DP + HFP + Wi-Fi + Orbe) plus Muse's BLE phone setup.

Apply to a disposable SDK after `prepare.sh M4.5`.
  python3 plus2_allinone.py <M4.5 esp32 dir> <M2.1 esp32 dir> <nimble_compat dir>

M4.5 removed BLE because Muse speaks NimBLE and the headset needs Bluedroid.
Here Muse's own BLE sources (as patched for M2.1) come back unchanged and
compile against nimble_compat, a NimBLE API on top of Bluedroid GATTS. One
owner (bt_core) runs the controller: BLE first means dual mode for setup,
classic first releases the BLE memory for the rest of the boot.
"""
from pathlib import Path
import re, shutil, sys

root, ref, compat = (Path(a) for a in sys.argv[1:4])
main, m = root / 'main', root / 'components/muse'


def edit(p, old, new, count=1):
    s = p.read_text()
    assert s.count(old) == count, (p, old, s.count(old))
    p.write_text(s.replace(old, new))


# 1. Bluetooth: Bluedroid dual mode instead of BR/EDR only.
board = root / 'devices/sdkconfig.muse-m5stack-stickc-plus2'
s = board.read_text()
s = re.sub(r'^CONFIG_(?:BT_BLE_ENABLED|BTDM_CTRL_MODE_\w+)=.*\n', '', s, flags=re.M)
s += """
# M5 tout-en-un: BLE phone setup beside A2DP/HFP (plus2_allinone.py)
CONFIG_BTDM_CTRL_MODE_BTDM=y
CONFIG_BT_BLE_ENABLED=y
CONFIG_BTDM_CTRL_BLE_MAX_CONN=1
CONFIG_BT_GATTS_ENABLE=y
CONFIG_BT_GATTC_ENABLE=n
CONFIG_BT_BLE_SMP_ENABLE=y
CONFIG_BT_BLE_42_FEATURES_SUPPORTED=y
CONFIG_BT_BLE_50_FEATURES_SUPPORTED=n
CONFIG_BT_SMP_MAX_BONDS=3
"""
board.write_text(s)

# 2. Muse's real BLE sources, exactly as M2.1 built them.
for rel in ('main/ble_server.c', 'components/muse/muse_ble.c'):
    shutil.copy(ref / rel, root / rel)

# 3. The NimBLE API on Bluedroid, inside the muse component (main requires it).
dst = m / 'nimble_compat'
shutil.copytree(compat / 'include', dst / 'include', dirs_exist_ok=True)
for name in ('nimble_compat.c', 'bt_core.c'):
    shutil.copy(compat / name, dst)
with (m / 'CMakeLists.txt').open('a') as f:
    f.write("""
# M5 tout-en-un: NimBLE API on Bluedroid for Muse's BLE setup.
if(CONFIG_MUSE_ENABLED AND CONFIG_BT_BLUEDROID_ENABLED)
    target_sources(${COMPONENT_LIB} PRIVATE "nimble_compat/nimble_compat.c" "nimble_compat/bt_core.c")
    target_include_directories(${COMPONENT_LIB} PUBLIC "nimble_compat/include")
endif()
""")

# 4. No factory test GATT on the Plus2 (factory_test.c stays out of the build).
(main / 'plus2_no_factory_test.c').write_text('''#include <stddef.h>
#include <stdbool.h>
#include "host/ble_gatt.h"
#include "factory_test.h"
// The Plus2 has no factory test service: an empty table, nothing to clean up.
static const struct ble_gatt_svc_def none[] = { { 0 } };
const struct ble_gatt_svc_def *factory_test_svcs(void) { return none; }
void factory_test_on_disconnect(void) {}
bool factory_test_allowed(bool set_up, bool window_open) { (void)set_up; (void)window_open; return false; }
''')
edit(main / 'CMakeLists.txt', '    "pairing_transcript.c"\n', '    "pairing_transcript.c"\n    "plus2_no_factory_test.c"\n')

# 5. The headset asks bt_core for the radio instead of owning the controller.
hs = m / 'headset.c'
edit(hs, '''    esp_bt_controller_config_t cfg = BT_CONTROLLER_INIT_CONFIG_DEFAULT();
    TRY(esp_bt_controller_mem_release(ESP_BT_MODE_BLE));
    TRY(esp_bt_controller_init(&cfg));
    TRY(esp_bt_controller_enable(ESP_BT_MODE_CLASSIC_BT));
    observe(0, false, false, true);
    esp_bluedroid_config_t host = BT_BLUEDROID_INIT_CONFIG_DEFAULT();
    TRY(esp_bluedroid_init_with_cfg(&host));
    TRY(esp_bluedroid_enable());
''', '''    // Shared with Muse's BLE setup: dual mode if setup runs, else classic only.
    TRY(bt_core_acquire(BT_CORE_CLASSIC));
    observe(0, false, false, true);
''')
edit(hs, '#include "headset.h"', '#include "headset.h"\n#include "bt_core.h"')
print('M5 tout-en-un applied')
