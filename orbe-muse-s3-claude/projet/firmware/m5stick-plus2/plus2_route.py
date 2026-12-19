"""M4.4: keep selected route across link losses. No automatic peer selection."""
from pathlib import Path
import sys
m=Path(sys.argv[1])/"components/muse"
def edit(file,old,new):
    p=m/file
    s=p.read_text()
    if s.count(old)!=1:
        raise SystemExit(f"Unexpected {file}: {old[:70]}")
    p.write_text(s.replace(old,new))

h="plus2_hfp.h"
c="plus2_hfp.c"
a="headset.c"
edit(h,"void plus2_hfp_flush", """enum { ROUTE_LOCAL, ROUTE_HFP, ROUTE_MUSIC };
void plus2_route_set(unsigned mode);
unsigned plus2_route_get(void);
void plus2_hfp_flush""")
edit(c,"static atomic_bool enabled", """static atomic_uint route;
void plus2_route_set(unsigned mode) { atomic_store(&route,mode); }
unsigned plus2_route_get(void) { return atomic_load(&route); }
static atomic_bool enabled""")
edit(c,"requested=enabled && slc;", "requested=plus2_route_get()==ROUTE_HFP;")
edit(c,'requested?"headset":"local"', 'requested?(enabled && slc?"headset":"silent-no-headset"):"local"')
edit(c,'        assistants++;',"""        assistants++;
        if (p->vra_rep.value==ESP_HF_VR_STATE_ENABLED && !requested)
            esp_hf_ag_vra_control(p->vra_rep.remote_addr,ESP_HF_VR_STATE_DISABLED);""")
edit(a,"    if(!atomic_load(&format)) return false;", """    if(!atomic_load(&format)) return plus2_route_get()!=ROUTE_LOCAL;""")
edit("boards/board_m5stack_stickc_plus2.c","if (plus2_hfp_busy()) {",
     "if (plus2_hfp_busy() || plus2_route_get()!=ROUTE_LOCAL) {")
edit(a,"    if (key == 'x') plus2_hfp_cancel();", """    if (key=='x') {
        plus2_route_set(ROUTE_LOCAL);
        plus2_hfp_cancel();
    }
    if (key=='m') ESP_LOGI(TAG,"route=%u selected=%u retries=%u",plus2_route_get(),selected,retry.attempts);""")
edit(a,"if(selected && linked && !play && !started) plus2_hfp_select(target);", """if(selected && linked && !play && !started) {
            plus2_route_set(ROUTE_HFP);
            plus2_hfp_select(target);
        }""")
edit(a,"        play = true;", """        plus2_route_set(ROUTE_MUSIC);
        play = true;""")
edit(a,"static void handle(Event *e, int64_t now)", """static bool restore_route;
static void command(int key, int64_t now);
static void handle(Event *e, int64_t now)""")
edit(a,"            retry = (retry_t){.enabled = true};", """            retry = (retry_t){.enabled = true};
            if (restore_route) {
                restore_route=false;
                if (plus2_route_get()==ROUTE_HFP) plus2_hfp_select(target);
                else if (plus2_route_get()==ROUTE_MUSIC) command('p',now);
            }""")
edit(a,"            bool reconnect = dialing", """            ESP_LOGI(TAG,"disconnect reason=%u",e->b);
            restore_route=selected && retry.enabled && plus2_route_get()!=ROUTE_LOCAL;
            bool reconnect = dialing""")
edit(a,"        memcpy(target, peers[key-'0'], sizeof target);", """        restore_route=false;
        memcpy(target, peers[key-'0'], sizeof target);""")
edit(a,"            if (e.name[0]) { post(&e); break; }\n        }",
     """            if (e.name[0]) break;
        }
        post(&e);""")
edit(a,"""        if (!scanning || count >= 10) break;
        for (unsigned i=0; i<count; ++i)
            if (!memcmp(peers[i], e->addr, sizeof target)) return;""",
     """        if (!scanning) break;
        for (unsigned i=0; i<count; ++i)
            if (!memcmp(peers[i], e->addr, sizeof target)) {
                if(e->name[0]) ESP_LOGI(TAG,"%u %s [%02x%02x]",i,e->name,e->addr[4],e->addr[5]);
                return;
            }
        if (count>=10) break;
        if(!e->name[0]) strcpy(e->name,"(unnamed)");""")
edit(a,"scan done, named devices=", "scan done, devices=")
edit(a,"count++, e->name, e->addr[4], e->addr[5]);","count, e->name, e->addr[4], e->addr[5]);\n        count++;")
