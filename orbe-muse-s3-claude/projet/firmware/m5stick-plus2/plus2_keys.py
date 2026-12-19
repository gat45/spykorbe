"""Observe HFP protocol events only. No button bindings or dialled data."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/"components/muse/plus2_hfp.c"
s=p.read_text()
if "case ESP_HF_VOLUME_CONTROL_EVT:" in s:
    raise SystemExit("HFP diagnostic already applied")
def add(marker, code):
    global s
    if s.count(marker)!=1:
        raise SystemExit("Unexpected HFP source: "+marker)
    s=s.replace(marker,code+marker)

add("static atomic_uint tx_nonzero", """static atomic_uint gains, answers, hangups, assistants, dials;
""")
add('    ESP_LOGI(TAG,"out_nonzero', """    ESP_LOGI(TAG,"controls volume=%u answer=%u hangup=%u assistant=%u dial=%u",
        (unsigned)gains,(unsigned)answers,(unsigned)hangups,(unsigned)assistants,(unsigned)dials);
""")
add("    case ESP_HF_CIND_RESPONSE_EVT:", """    case ESP_HF_VOLUME_CONTROL_EVT:
        gains++;
        ESP_LOGI(TAG,"control gain=%s level=%d",
            p->volume_control.type==ESP_HF_VOLUME_TYPE_SPK ? "speaker" : "mic",
            p->volume_control.volume);
        break;
    case ESP_HF_ATA_RESPONSE_EVT:
        answers++;
        ESP_LOGI(TAG,"control answer");
        break;
    case ESP_HF_CHUP_RESPONSE_EVT:
        hangups++;
        ESP_LOGI(TAG,"control hangup");
        break;
    case ESP_HF_BVRA_RESPONSE_EVT:
        assistants++;
        ESP_LOGI(TAG,"control assistant=%d",(int)p->vra_rep.value);
        break;
    case ESP_HF_DIAL_EVT:
        dials++;
        ESP_LOGI(TAG,"control dial ignored");
        break;
""")
# CLCC index zero only terminates the list. Report active Muse calls first.
add("        esp_hf_ag_clcc_response(p->clcc_rep.remote_addr,0,", """        if (requested) {
            esp_hf_ag_clcc_response(p->clcc_rep.remote_addr,1,
                ESP_HF_CURRENT_CALL_DIRECTION_OUTGOING,ESP_HF_CURRENT_CALL_STATUS_ACTIVE,
                ESP_HF_CURRENT_CALL_MODE_VOICE,ESP_HF_CURRENT_CALL_MPTY_TYPE_SINGLE,
                "",ESP_HF_CALL_ADDR_TYPE_UNKNOWN);
        }
""")
p.write_text(s)
