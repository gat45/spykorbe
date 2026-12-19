
# 19/12 c. 24 images per second. Measured (cap-burst): scene ~39 ms + enlargement ~19 ms, one after the other
# on Muse's UI thread (~58 ms, ~12 fps) while the other core runs the neurons (~2 ms a step). Now a render
# task ("orbr", PSRAM stack) draws the scene at up to 25 fps into one of three grids; Muse's UI shows the
# last finished one (taken between two refreshes, never during one, so no strip mixes two frames). With
# three grids a frame that ends a little after a tick costs that frame only, not every other tick.
# Neuron time is unchanged (the worker and submit() as before). The cloud is a real recruitment: the burst
# detector asks gov.h for neurons (orb_boost); the pulse plays when the worker has really grown the
# population, with as many somas as the page's formula gives for the neurons added.

_p = px.read_text()
_rep = [
 ("static ORB_RAM uint16_t grid[192*192];\n",
  "static ORB_RAM uint16_t grid_mem[3][192*192];   /* s3_18.py 19/12: on screen, ready, being drawn */\n"
  "static uint16_t *grid=grid_mem[1];                 /* the one being drawn */\n"
  "static uint16_t *volatile orb_front=grid_mem[0];  /* the one on screen (scaler, cells) */\n"),
 ("    return (unsigned)x<64 && (unsigned)y<64 ? grid[(3*y)*192+3*x] : 0;\n",
  "    return (unsigned)x<64 && (unsigned)y<64 ? orb_front[(3*y)*192+3*x] : 0;\n"),
 ("void muse_pixel_scale(uint16_t *dst,int stride_px,int x0,int x1,int y0,int y1) {\n",
  "void muse_pixel_scale(uint16_t *dst,int stride_px,int x0,int x1,int y0,int y1) {\n"
  "    const uint16_t *grid=(const uint16_t *)orb_front;   /* s3_18.py 19/12: the last finished frame */\n"),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, (_p.count(_a), _a[:70])
    _p = _p.replace(_a, _b)

_a = "void muse_pixel_render(const muse_pose_t *pose) {\n"
assert _p.count(_a) == 1
_p = _p.replace(_a, r"""/* s3_18.py 19/12: the render task and three frame grids: orb_gf on screen, orb_gr finished and not yet
   shown (-1: none), orb_gd being drawn. The UI takes orb_gr; the task draws into the one left free. */
static volatile int orb_gf=0, orb_gr=-1, orb_ractive, orb_rbusy, orb_rfail;
static volatile int64_t orb_rkick_us;   /* the UI's last frame request: the task stops 200 ms after */
static float orb_rangle;
static uint32_t orb_rcost_sum, orb_rcost_max, orb_rframes;
static portMUX_TYPE orb_rmux=portMUX_INITIALIZER_UNLOCKED;
static void orb_fill(uint16_t *g) {
    uint32_t v=bg|((uint32_t)bg<<16), *p=(uint32_t *)g;
    for(int i=0;i<192*192/2;i++) p[i]=v;
}
static void orb_draw_frame(void) {   /* one frame into orb_gd, then it becomes the ready one */
    int64_t t0=esp_timer_get_time();
    grid=grid_mem[orb_gd];
    orb_fill(grid);
    scene_web(orb_rangle);   /* lists its crisp centres in orb_gd's list */
    unsigned cost=(unsigned)(esp_timer_get_time()-t0);
    orb_rcost_sum+=cost; if(cost>orb_rcost_max) orb_rcost_max=cost; orb_rframes++;
    taskENTER_CRITICAL(&orb_rmux);
    int old=orb_gr;
    orb_gr=orb_gd;
    orb_gd=old>=0 ? old : 3-orb_gf-orb_gr;   /* a skipped frame's grid, or the one nobody holds */
    taskEXIT_CRITICAL(&orb_rmux);
}
static void orb_render_task(void *arg) {
    (void)arg;
    TickType_t start=xTaskGetTickCount();
    for(;;) {
        if(orb_ractive && esp_timer_get_time()-orb_rkick_us>200000) orb_ractive=0;   /* no UI asking: other page, off */
        if(!orb_ractive) { orb_rbusy=0; ulTaskNotifyTake(pdTRUE,portMAX_DELAY); start=xTaskGetTickCount(); continue; }
        orb_rbusy=1;
        orb_draw_frame();
        vTaskDelayUntil(&start,pdMS_TO_TICKS(40));   /* at most 25 frames a second */
    }
}
static int orb_render_start(void) {
    if(orb_rtask || orb_rfail) return orb_rtask!=NULL;
    if(xTaskCreatePinnedToCoreWithCaps(orb_render_task,"orbr",8192,NULL,1,&orb_rtask,tskNO_AFFINITY,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT)!=pdPASS) {
        orb_rtask=NULL; orb_rfail=1;
        ESP_LOGW("spykorbe","render task: not created, drawing on the UI thread");
        return 0;
    }
    ESP_LOGI("spykorbe","render task: frames drawn beside the UI (three grids, PSRAM stack)");
    return 1;
}
static void orb_grid_clear_all(void) {   /* stop the task, then all frames (pause, sleep) */
    orb_ractive=0;
    for(int i=0;i<60 && orb_rbusy;i++) vTaskDelay(pdMS_TO_TICKS(2));
    if(orb_rbusy) return;
    for(int k=0;k<3;k++) orb_fill(grid_mem[k]);
    orb_gr=-1;
}
""" + _a, 1)

_rep = [
 ("    for(int i=0;i<192*192;i++) grid[i]=bg;\n    if(sleeping) { last=-1; frame_t=-1; return; }\n",
  "    if(sleeping) { orb_grid_clear_all(); last=-1; frame_t=-1; return; }   /* s3_18.py 19/12 */\n"),
 ("            for(int i=0;i<192*192;i++) grid[i]=bg;\n            revision++; orb_paused=1;\n            ESP_LOGI(\"spykorbe\",\"Orbe paused (Muse avatar)\");",
  "            orb_grid_clear_all();   /* s3_18.py 19/12: all frames */\n            revision++; orb_paused=1;\n            ESP_LOGI(\"spykorbe\",\"Orbe paused (Muse avatar)\");"),
 ("    orb_t=pose->t;\n    core_on=orb_budget_ok && mapped_px>=192;   /* s3_18.py 19/12: crisp centres only with the smooth scaler */\n"
  "    scene_web(angle);   /* s3_18.py: the GENESIS look */\n"
  "    static unsigned frames, cost_sum, cost_max;\n    static int64_t report_at;\n"
  "    unsigned cost=(unsigned)(esp_timer_get_time()-t0);\n    frames++; cost_sum+=cost; if(cost>cost_max) cost_max=cost;\n",
  "    static unsigned frames, cost_sum, cost_max;\n    static int64_t report_at;\n"
  "    orb_rangle=angle; orb_t=pose->t; core_on=orb_budget_ok && mapped_px>=192;   /* read by the next frame drawn */\n    orb_rkick_us=esp_timer_get_time();\n"
  "    if(orb_render_start()) {   /* s3_18.py 19/12: drawn beside the UI */\n"
  "        if(!orb_ractive) { orb_ractive=1; xTaskNotifyGive(orb_rtask); }\n"
  "    } else orb_draw_frame();   /* as before: drawn here */\n"
  "    int shown=-1;\n"
  "    taskENTER_CRITICAL(&orb_rmux);\n"
  "    if(orb_gr>=0) { orb_gf=orb_gr; orb_gr=-1; shown=orb_gf; }\n"
  "    taskEXIT_CRITICAL(&orb_rmux);\n"
  "    if(shown>=0) { orb_front=grid_mem[shown]; core_front=shown; frames++; }   /* grid and centres together */\n"
  "    cost_sum=orb_rcost_sum; cost_max=orb_rcost_max;\n"),
 ('"draw: %u frames/10s scene avg=%uus max=%uus scale=%uus/s%s",\n                               frames,cost_sum/frames,cost_max,orb_scale_us/10,orb_budget_ok?" smooth":" plain");',
  '"draw: %u frames/10s shown, %u drawn, render avg=%uus max=%uus scale=%uus/s%s",\n'
  '                               frames,orb_rframes,orb_rframes?cost_sum/orb_rframes:0,cost_max,orb_scale_us/10,orb_budget_ok?" smooth":" plain");'),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, (_p.count(_a), _a[:70])
    _p = _p.replace(_a, _b)
_a = "        report_at=t0+10000000LL; frames=cost_sum=cost_max=0; orb_scale_us=0;\n"
assert _p.count(_a) == 1
_p = _p.replace(_a, "        report_at=t0+10000000LL; frames=cost_sum=cost_max=0; orb_scale_us=0;\n        orb_rcost_sum=orb_rcost_max=orb_rframes=0;\n")
if '#include "freertos/idf_additions.h"' not in _p:
    _p = _p.replace('#include "freertos/queue.h"\n', '#include "freertos/queue.h"\n#include "freertos/idf_additions.h"\n', 1)
assert 'idf_additions.h' in _p
px.write_text(_p)

_t = sc.read_text()
_rep = [
 ("static volatile int core_front=-1;   /* the list of the frame on screen (-1: none) */\n",
  "static volatile int core_front=-1;   /* the list of the frame on screen (-1: none) */\nstatic TaskHandle_t orb_rtask;   /* s3_18.py 19/12: the render task (muse_pixel.c) */\n"),
 ("      if(orb_pulse_t0<0 && t-last>7 && fired>ema*1.8f+3) { orb_grow_req=.45f; last=t; }\n",
  "      if(orb_pulse_t0<0 && t-last>7 && fired>ema*1.8f+3 && orb_boost()) last=t;   /* 19/12: real neurons (gov.h) */\n"),
 ("    unsigned somas=(unsigned)(24+40*strength); if(somas>64) somas=64;\n",
  "    unsigned add=orb_grow_add, somas=add ? (unsigned)(20+8*log2f(1+add)+.5f) : (unsigned)(24+40*strength);   /* the page's formula */\n"
  "    orb_grow_add=0;\n    if(somas<20) somas=20;\n    if(somas>64) somas=64;\n"),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, (_t.count(_a), _a[:70])
    _t = _t.replace(_a, _b)
sc.write_text(_t)
_p = px.read_text()
_a = "        muse_face_render(pose); last=-1; return;"
assert _p.count(_a) == 1, _p.count(_a)
_p = _p.replace(_a, "        orb_ractive=0;   /* s3_18.py 19/12: no Orbe frames behind Muse's face */\n        muse_face_render(pose); last=-1; return;")
px.write_text(_p)
print('s3_18: render task beside the UI (three grids, swapped between refreshes); real neuron boosts drive the cloud')
