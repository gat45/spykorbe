// Run the actual worker on a deterministic clock with no LVGL callbacks.
#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
#include "orb_budget.h"
typedef void *QueueHandle_t;
typedef uint32_t TickType_t;
typedef unsigned muse_mode_t;
typedef unsigned muse_voice_view_t;
enum { MUSE_MODE_OFF=WM_OFF, MUSE_MODE_IDLE=WM_IDLE, MUSE_MODE_SPEAKING=WM_SPEAK,
       MUSE_MODE_LISTENING=WM_LISTEN, MUSE_MODE_COUNT=7 };
enum { MUSE_VOICE_VIEW_NONE, MUSE_VOICE_VIEW_LISTENING, MUSE_VOICE_VIEW_WORKING,
       MUSE_VOICE_VIEW_SPEAKING };
typedef struct { unsigned n, pulse; float rates[11]; } OrbView;
static Orb brain;
static OrbView view, published;
static OrbWorld world;
static WorldPrediction prediction;
static struct { int ready; } forecast;
static unsigned world_phase, world_deferred, ticks, publications, starts;
static jmp_buf done;
#define pdMS_TO_TICKS(t) (t)
#define pdPASS 1
#define ESP_LOGE(tag,...) assert(0)
#define ESP_LOGI(tag,...) ((void)0)
static uint32_t xTaskGetTickCount(void) { return ticks*100; }
static int64_t esp_timer_get_time(void) { return ticks*100000LL; }
static bool muse_voice_wifi_busy(void) { return ticks>=10 && ticks<200; }
static unsigned muse_state_mode(void *p) {
    (void)p;
    if(ticks<10 || ticks>=200) return WM_IDLE;
    return ticks<50 ? WM_LISTEN : ticks<100 ? WM_THINK : WM_SPEAK;
}
static unsigned muse_voice_call_view(void) {
    if(!muse_voice_wifi_busy()) return MUSE_VOICE_VIEW_NONE;
    return ticks<50 ? MUSE_VOICE_VIEW_LISTENING :
        ticks<100 ? MUSE_VOICE_VIEW_WORKING : MUSE_VOICE_VIEW_SPEAKING;
}
static float muse_state_level(void) { return (ticks%11)*.08f; }
static float muse_state_happiness(void) { return 0; }
static bool muse_voice_reply_waiting(void) { return false; }
static void snapshot(OrbView *out) { out->n=brain.large?200:100; out->pulse=brain.pulse; }
static void orb_load(Orb *o) { o->large=1; }
static void world_load(void) {}
static void orb_stats(void) {}
static void observe_device(float *u,float *rates,unsigned us) {(void)u;(void)rates;(void)us;}
static void world_observe(unsigned us) {
    world_phase=muse_state_mode(NULL);
    WorldSample s={.phase=world_phase,.ms=ticks*100,.value={56000,43000,194000,160000,us}};
    prediction=world_step(&world,&s);
}
static void orb_save(Orb *o) { (void)o; assert(!muse_voice_wifi_busy()); }
static void world_save(void) { assert(!muse_voice_wifi_busy()); }
static void xQueueOverwrite(QueueHandle_t q,OrbView *out) {
    assert(q==&published); published=*out; publications++;
#ifdef ORB_PRIORITY
    if(muse_voice_wifi_busy()) assert(out->n==100 && !out->pulse && brain.phase==1);
    if(ticks==215) assert(out->n==200 && !out->pulse);
#endif
}
static QueueHandle_t xQueueCreate(int count,size_t size) {
    assert(count==1 && size==sizeof published);
    return &published;
}
static void xQueuePeek(QueueHandle_t q,OrbView *v,int wait) {
    assert(q==&published && !wait); *v=published;
}
static int xTaskCreate(void (*worker)(void *),const char *name,int stack,void *arg,int priority,void *out) {
    (void)worker;(void)name;(void)stack;(void)arg;(void)priority;(void)out;
    starts++; return pdPASS;
}
static void vQueueDelete(QueueHandle_t q) { (void)q;assert(0); }
static void vTaskDelay(int t) { (void)t;assert(0); }
static int xTaskDelayUntil(TickType_t *at, unsigned dt) {
    assert(*at==ticks*100 && dt==100);
    if(++ticks==300) longjmp(done,1);
    return 1;
}
#include "orb_worker.h"

int main(void)
{
    orb_start();
    orb_start();
    assert(starts==1);
    if(!setjmp(done)) orb_worker(&published);
    assert(publications==300 && !view.n && world.scored==290);
    assert(brain.net[brain.large].length==16);
    submit(NULL);
    assert(view.n==published.n && view.n);
    printf("No renderer: %u observations, %u scored, %u task\n",publications,world.scored,starts);
}
