"""M4-HFP applies on top of M3-BT only. Preserve Muse's Wi-Fi status reporting."""
from pathlib import Path
import shutil
import sys

root=Path(sys.argv[1])
m=root/'components/muse'
bt=Path(__file__).parent/'bluetooth'

def edit(p,old,new):
    s=p.read_text()
    if s.count(old)!=1:
        raise SystemExit(f"Unexpected {p.name}: {old[:40]}")
    p.write_text(s.replace(old,new))

p=root/'devices/sdkconfig.muse-m5stack-stickc-plus2'
edit(p,'CONFIG_BTDM_CTRL_BR_EDR_MAX_SYNC_CONN=0','''CONFIG_BTDM_CTRL_BR_EDR_MAX_SYNC_CONN=1
CONFIG_BT_HFP_ENABLE=y
CONFIG_BT_HFP_CLIENT_ENABLE=n
CONFIG_BT_HFP_AG_ENABLE=y
CONFIG_BT_HFP_AUDIO_DATA_PATH_HCI=y
CONFIG_BTDM_CTRL_BR_EDR_SCO_DATA_PATH_HCI=y
CONFIG_BT_HFP_WBS_ENABLE=y
CONFIG_BT_HFP_USE_EXTERNAL_CODEC=n''')
edit(m/'CMakeLists.txt','        "headset.c"','        "headset.c"\n        "plus2_hfp.c"')
for fn in ['plus2_hfp.c','plus2_hfp.h','hf_pcm.h']:
    shutil.copy(bt/fn,m)
p=m/'headset.c'
edit(p,'#include "headset.h"', '#include "headset.h"\n#include "plus2_hfp.h"')
edit(p,'void headset_flush(void) {','void headset_flush(void) { plus2_hfp_flush();')
edit(p,'    if(!atomic_load(&format)) return false;', '''    if(plus2_hfp_write(src,count,volume)) return true;
    if(!atomic_load(&format)) return false;''')
edit(p,'    if (key == \'m\') observe', '''    if (key == 'm') plus2_hfp_stats();
    if (key == 'h' && selected && linked && !play && !started) plus2_hfp_select(target);
    if (key == 'x') plus2_hfp_cancel();
    if (key == 'm') observe''')
edit(p,'    if (key == \'p\' && linked', '''    if (key == 'p' && plus2_hfp_busy()) return;
    if (key == 'p') plus2_hfp_cancel();
    if (key == 'p' && linked''')
edit(p,'            linked = started = dialing = false;', '''            plus2_hfp_cancel();
            linked = started = dialing = false;''')
edit(p,'    TRY(esp_a2d_source_init());','    TRY(esp_a2d_source_init());\n    TRY(plus2_hfp_init());')
edit(p,'        service(now);','        service(now);\n        plus2_hfp_tick();')
edit(p,'p route Muse','h headset mic | p A2DP')
edit(m/'muse_input.c','"spmx0123456789"','"shpmx0123456789"')
p=m/'muse_voice.c'
edit(p,'    } else muse_voice_call_start();','''    } else {
        plus2_hfp_call(true);
        muse_voice_call_start();
    }''')
edit(p,'    if (!atomic_load(&s_shutdown)) go_idle(ended && text[0] ? text : "Call ended");',
        '''    if(!ptt) plus2_hfp_call(false);
    if (!atomic_load(&s_shutdown)) go_idle(ended && text[0] ? text : "Call ended");''')
edit(p,'#include "muse_voice.h"', '#include "muse_voice.h"\n#include "plus2_hfp.h"')
p=m/'muse_audio.c'
edit(p,'#include "headset.h"', '#include "headset.h"\n#include "plus2_hfp.h"')
edit(p,'        /* A mic without a codec:', '''        if(plus2_hfp_read(mono,n)) {
            mono+=n;
            frames-=n;
            continue;
        }
        /* A mic without a codec:''')
p=m/'muse_ble.c'
sdk=(root/'original_muse_ble.txt').read_text()
headers='\n'.join(line for line in sdk.splitlines() if line.startswith('#include ') and
    not any(token in line for token in ['host/','wg1200','nimble','services/','mbedtls/','ble_hs','ble_gap']))
helpers=sdk[sdk.index('static char s_name['):sdk.index('static bool parse_int(')]
headers='\n'.join(line for line in headers.splitlines() if line.split('"')[1:2] in
    [[n] for n in ('esp_app_desc.h','muse_state.h','muse_chat.h','muse_link.h','muse_settings.h','muse_wifi.h','muse_voice.h')])
s=p.read_text()
s=s.replace('void muse_ble_set_name(const char *name) {  }','void muse_ble_set_name(const char *name) { strlcpy(s_name,name,sizeof s_name); }')
s=s[:s.index('int muse_ble_status_json')]+'int muse_ble_status_json(char *out,size_t len) { return build_status(out,len); }\n'+s[s.index('const struct ble_gatt_svc_def *muse_ble_services'):]
p.write_text('#include "muse_ble.h"\n#include <string.h>\n#include <stdio.h>\n'+headers+'\n'+helpers+s)
