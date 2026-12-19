"""M4.1, manual selection from the classic controller bond list after restart."""
from pathlib import Path
import sys
m = Path(sys.argv[1])/'components/muse'

def edit(file,old,new):
    p=m/file
    code=p.read_text()
    assert code.count(old)==1,old
    p.write_text(code.replace(old,new))

edit('muse_input.c','"shpmx0123456789"','"sbhpmx0123456789"')
edit('headset.c',"    if (key == 's' && !linked && !selected) {","""    if (key == 'b' && !linked && !selected) {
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
    if (key == 's' && !linked && !selected) {""")
edit('headset.c',"if(!starting && key=='s')","if(!starting && (key=='s' || key=='b'))")
edit('headset.c','ready=%u | s scan','ready=%u | b stored | s scan')
edit('headset.c','    if (key == \'h\' && selected && linked && !play && !started) plus2_hfp_select(target);',"""    if(key=='h') {
        if(selected && linked && !play && !started) plus2_hfp_select(target);
        else ESP_LOGW(TAG,"connect headset first, without A2DP playback");
    }""")
edit('headset.c','bool headset_active(void) { return atomic_load(&format)!=0; }',
     'bool headset_active(void) { return plus2_hfp_busy() || atomic_load(&format)!=0; }')
