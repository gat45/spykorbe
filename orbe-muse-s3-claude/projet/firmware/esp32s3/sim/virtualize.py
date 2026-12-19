"""Only for a separate, disposable QEMU build. Never for a physical device."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve()/'components/muse'
p=root/'boards/board_waveshare_s3_206.c'
s=p.read_text()
assert 'virtual-panel.h' not in s and 'bsp_display_new' in s
s=s.replace('static esp_lcd_touch_handle_t s_tp;', '#include "virtual-panel.h"')
s=s.replace('.audio_init = audio_init,','.audio_init = NULL,')
s=s.replace('static esp_err_t audio_init(', 'static __attribute__((unused)) esp_err_t audio_init(')
a=s.index('    esp_lcd_panel_handle_t panel;')
b=s.index('    const esp_lv_adapter_display_config_t',a)
s=s[:a]+'''    esp_lcd_panel_handle_t panel=&virtual_panel;
    s_io=&virtual_io;
    ESP_LOGW(TAG,"SIMULATION ONLY virtual panel");
'''+s[b:]
a=s.index('    if (bsp_touch_new')
b=s.index('    if (!*touch',a)
s=s[:a]+'''    lv_tick_set_cb(virtual_ms);
    *touch=lv_indev_create();
    if (*touch) {
        lv_indev_set_type(*touch,LV_INDEV_TYPE_POINTER);
        lv_indev_set_display(*touch,disp);
        lv_indev_set_read_cb(*touch,no_touch);
    }
'''+s[b:]
p.with_name("virtual-panel.h").write_bytes(Path(__file__).with_name("virtual-panel.h").read_bytes())
p.write_text(s)
avatar=root/'avatar/muse_pixel.c'
avatar.write_text(avatar.read_text().replace('    scene(angle);','''    scene(angle);
    if (revision==1 || revision%10==0)
        ESP_LOGI("orb_scene","frame=%u neurons=%u",revision,view.n);'''))
