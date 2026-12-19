"""Exercise generated M4.3 control handlers without a headset or a microphone."""
from pathlib import Path
import tempfile
import subprocess
import sys
s=(Path(sys.argv[1])/"components/muse/plus2_hfp.c").read_text()
cases=s[s.index("    case ESP_HF_VOLUME_CONTROL_EVT:"):s.index("    case ESP_HF_CIND_RESPONSE_EVT:")]
code="""
#include <stdio.h>
#include <stdatomic.h>
#include <assert.h>
#define ESP_HF_VR_STATE_ENABLED 1
#define esp_hf_ag_vra_control(...) (disabled++)
static int requested,disabled;
#define ESP_LOGI(tag,...) do {printf(__VA_ARGS__); puts("");} while(0)
enum { ESP_HF_VOLUME_TYPE_SPK=0, ESP_HF_VOLUME_CONTROL_EVT, ESP_HF_ATA_RESPONSE_EVT,
       ESP_HF_CHUP_RESPONSE_EVT, ESP_HF_BVRA_RESPONSE_EVT, ESP_HF_DIAL_EVT };
typedef struct {
    struct { int type,volume; } volume_control;
    struct { int value; } vra_rep;
} event_data;
static atomic_uint gains, answers, hangups, assistants, dials;
static void handle(int event,event_data *p){
    switch(event){
"""+cases+"""
    }
}
int main(void){
    (void)disabled; (void)requested;
    event_data data={0};
    for(int i=0;i<3;i++){
        data.volume_control.volume=i==1 ? 6 : 5;
        handle(ESP_HF_VOLUME_CONTROL_EVT,&data);
    }
    for(int k=ESP_HF_ATA_RESPONSE_EVT;k<=ESP_HF_DIAL_EVT;k++) handle(k,&data);
    data.vra_rep.value=1;
    handle(ESP_HF_BVRA_RESPONSE_EVT,&data);
    assert(gains==3 && answers==1 && hangups==1 && assistants==2 && dials==1);
}
"""
with tempfile.TemporaryDirectory() as work:
    exe=Path(work)/'keys'
    subprocess.run(['gcc','-Wall','-Werror','-std=c11','-x','c','-','-o',exe],input=code,text=True,check=True)
    lines=subprocess.check_output([exe],text=True).splitlines()
    assert lines[:3]==[f"control gain=speaker level={v}" for v in (5,6,5)]
    assert lines[3:]==["control answer","control hangup","control assistant=0","control dial ignored","control assistant=1"]
    print("HFP controls OK (simulated)")
