// M6 s26: the Orbe talks in the headset while Muse rests. Included by orb_worker.h,
// runs on the "orbe" task every 100 ms. ORBE V2 writes the text (2 tokens a tick at
// most), orbe_voice.h turns each character into a babble sound, headset_write() sends
// it over A2DP like Muse's voice. The text shows as a caption hint, a word at a time.
// Muse always wins: any listening, thinking, speaking, call or Wi-Fi voice stops it.
#include "esp_heap_caps.h"
#include "muse_settings.h"
#include "orbe_talk.h"
#include "orbe_voice.h"
int headset_level(void);
enum { OT_TARGET=4800, OT_CHUNK=160, OT_IDLE_TICKS=400, OT_LEAD=12 };   // 300 ms ahead; 40 s calm
static ORB_RAM talk_t ot_talk;
static ORB_RAM vox_t ot_vox;
static ORB_RAM int16_t ot_pcm[OT_CHUNK];
static int ot_said, ot_full, ot_quiet;
static unsigned ot_phrases, ot_samples;
static bool ot_on, ot_text_only;
static int64_t ot_last, ot_gen_sum, ot_gen_max;

static void ot_caption(void)
{
    char buf[104];
    int start=ot_said>64?ot_said-64:0, n=0;
    while(start>0 && start<ot_said && ot_talk.text[start-1]!=' ') start++;
    if(start>0) { memcpy(buf,"...",3); n=3; }
    for(int i=start;i<ot_said && n<98;i++) {
        unsigned c=ot_talk.text[i];
        if(c<0x80) buf[n++]=(char)c;
        else { buf[n++]=(char)(0xC0|c>>6); buf[n++]=(char)(0x80|(c&0x3F)); }
    }
    buf[n]=0;
    muse_state_set_hint(buf);
}

static void ot_end(const char *why)
{
    ESP_LOGI("orbe-talk","phrase=%u %s T=%.2f f0=%.0f tokens=%d chars=%d gen avg=%lld us max=%lld us audio=%s %u ms: %s",
             ot_phrases,why,ot_talk.temp,ot_vox.base,ot_talk.tokens,ot_talk.len,
             ot_gen_sum/(ot_talk.tokens?ot_talk.tokens:1),ot_gen_max,ot_text_only?"text-only":"headset",
             ot_samples/16,ot_talk.raw);
    ot_on=false;
    ot_talk.active=0;
    ot_quiet=0;
}

static void orb_talk_step(muse_mode_t mode,muse_voice_view_t call,const OrbView *view)
{
    extern atomic_bool plus2_note_sco;
    bool calm=mode==MUSE_MODE_IDLE && call==MUSE_VOICE_VIEW_NONE && !muse_voice_wifi_busy() &&
              !atomic_load(&plus2_note_sco);
    int64_t now=esp_timer_get_time();
    if(!calm) {
        ot_quiet=0;
        if(ot_on) {
            headset_flush();   /* drop our babble before Muse's voice comes */
            ot_end("stopped for Muse");
        }
        return;
    }
    if(!ot_on) {
        if(++ot_quiet<OT_IDLE_TICKS || !view->n) return;
        ot_quiet=0;
        if(!ot_talk.ctx) ot_talk.ctx=heap_caps_aligned_alloc(ov_align(),ov_size(),MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
        if(!ot_talk.ctx) { ESP_LOGW("orbe-talk","no PSRAM for the model"); return; }
        static const char *const prompts[]={"Il était une fois","Le petit chat","Lucie","La nuit",
            "Le soleil","Un jour","Elle","Le chat"};
        /* The cells choose: the opening from the most active one, temperature and pitch
           from the mean. The model itself never sees them. */
        int best=0;
        float mean=0;
        for(int f=0;f<11;f++) {
            float r=isfinite(view->rates[f])?view->rates[f]:0;
            mean+=r/11;
            if(r>view->rates[best]) best=f;
        }
        unsigned seed=(unsigned)now^(view->n<<16)^(ot_phrases*2654435761u);
        int64_t t0=esp_timer_get_time();
        talk_start(&ot_talk,prompts[best%8],.55f+.45f*mean,seed);
        ot_gen_max=esp_timer_get_time()-t0;   /* the prompt, up to 16 steps */
        ot_gen_sum=0;
        vox_start(&ot_vox,170+110*mean,seed*7u);
        ot_said=ot_full=0;
        ot_samples=0;
        ot_text_only=false;
        ot_last=now;
        ot_on=ot_talk.active;
        ot_phrases++;
        return;
    }
    for(int k=0;k<2 && ot_talk.active && ot_talk.len-ot_said<2*OT_LEAD;k++) {
        int64_t t0=esp_timer_get_time();
        talk_tick(&ot_talk);
        int64_t dt=esp_timer_get_time()-t0;
        ot_gen_sum+=dt;
        if(dt>ot_gen_max) ot_gen_max=dt;
    }
    if(!ot_said && ot_talk.active && ot_talk.len<OT_LEAD) { ot_last=now; return; }   /* head start */
    int vol=muse_settings_volume();
    int level=ot_text_only || vol<=0 ? -1 : headset_level();
    int need;
    if(level>=0) {
        need=level<OT_TARGET?OT_TARGET-level:0;
        if(need) ot_full=0;
        else if(++ot_full>30) {   /* 3 s without the headset taking any: show the text only */
            ot_text_only=true;
            ESP_LOGW("orbe-talk","headset not playing: text only");
        }
    } else need=(int)((now-ot_last)*16/1000);   /* no headset: keep the speech pace for the text */
    ot_last=now;
    if(need>OT_TARGET) need=OT_TARGET;
    bool word=false;
    while(need>0) {
        if(!ot_vox.left) {
            if(ot_said<ot_talk.len) {
                int from=ot_said;
                vox_next(&ot_vox,ot_talk.text,ot_talk.len,&ot_said);
                for(int i=from;i<ot_said;i++) {
                    unsigned c=ot_talk.text[i];
                    word|=c==' ' || c==',' || c=='.' || c=='!' || c=='?';
                }
            } else if(ot_talk.active) vox_set(&ot_vox,20,0,300,900,0,0);   /* text late: 20 ms pause */
            else break;
        }
        unsigned n=(unsigned)need;
        if(n>ot_vox.left) n=ot_vox.left;
        if(n>OT_CHUNK) n=OT_CHUNK;
        vox_render(&ot_vox,ot_pcm,n);
        if(level>=0) headset_write(ot_pcm,n,vol);
        ot_samples+=n;
        need-=(int)n;
    }
    if(word) ot_caption();
    if(!ot_talk.active && ot_said>=ot_talk.len && !ot_vox.left) {
        ot_caption();
        ot_end("done");
    }
}
