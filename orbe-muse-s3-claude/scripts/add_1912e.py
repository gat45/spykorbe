
# 19/12 e. The eleven faces, driven by the SNN and a world model only. The SNN's face rates are its latent
# state; a small world model of the faces (JEPA-style: it predicts in that latent space, not in pixels)
# predicts the next step's rates as a change from the last one (persistence is its baseline). The render,
# 25 fps, follows the predicted path between two neuron steps (10 Hz), and the next real step corrects it:
# no invented motion, and a face's edges brighten by how much the prediction missed. The planes move 2.5x
# further (0.14, convex and no edge below 0.18 up to 0.15: geo11 check). Its skill against persistence is
# logged. Plus the UI's own timing (ticks, interval, scale per tick), to see what still limits the frames
# shown, and one reader per copy of the view (UI thread, render task).

_p = px.read_text()
_rep = [
 ("    float rates[11], potential;\n",
  "    float rates[11], potential;\n    float pred[11], surprise[11];   /* s3_18.py 19/12 e: the faces' world model */\n    int64_t t_us; unsigned dt_us;\n"),
 ("static OrbView view;\n", "static OrbView view;\nstatic OrbView view_ui;   /* s3_18.py 19/12 e: the UI thread's copy (view: the frame being drawn) */\n"),
 ("static QueueHandle_t inputs, frames;\n", r"""static QueueHandle_t inputs, frames;
/* s3_18.py 19/12 e: the faces' world model, in neuron time. Per face: the change to the next step, from
   its last change, its neighbours' mean minus its own rate, and its own rate; NLMS, 11x4 weights. */
static const uint16_t face_nb[11]={0x02e,0x05d,0x0b3,0x163,0x2c6,0x58d,0x31a,0x634,0x668,0x5d0,0x3a0};
static struct { float w[11][4], x[11][4], r[11], err[11], perr[11]; int64_t t; float dt; unsigned seen; } fwm;
static void faces_step(OrbView *v) {
    int64_t now=esp_timer_get_time();
    float nbm[11];
    for(int f=0;f<11;f++) {
        float s=0; int k=0;
        for(int g=0;g<11;g++) if(face_nb[f]>>g&1) { s+=v->rates[g]; k++; }
        nbm[f]=k ? s/k : 0;
    }
    for(int f=0;f<11;f++) {
        float r=isfinite(v->rates[f]) ? v->rates[f] : 0, d=r-fwm.r[f];
        v->surprise[f]=0;
        if(fwm.seen) {   /* learn from the step just seen */
            float p=0, nx=1e-3f;
            for(int k=0;k<4;k++) { p+=fwm.w[f][k]*fwm.x[f][k]; nx+=fwm.x[f][k]*fwm.x[f][k]; }
            float e=d-p;
            for(int k=0;k<4;k++) fwm.w[f][k]+=.2f*e*fwm.x[f][k]/nx;
            fwm.err[f]+=.05f*(e*e-fwm.err[f]);
            fwm.perr[f]+=.05f*(d*d-fwm.perr[f]);
            v->surprise[f]=fminf(2.f,fabsf(e)/(sqrtf(fwm.perr[f])+.02f));
        }
        float x[4]={.1f, fwm.seen ? d : 0, nbm[f]-r, r};
        float p=0;
        for(int k=0;k<4;k++) { fwm.x[f][k]=x[k]; p+=fwm.w[f][k]*x[k]; }
        float q=r+p;
        v->pred[f]=q<0 ? 0 : q>1 ? 1 : q;
        fwm.r[f]=r;
    }
    if(fwm.seen) {
        float dt=(float)(now-fwm.t);
        fwm.dt+=(dt-fwm.dt)*(fwm.dt>0 ? .1f : 1.f);
    }
    fwm.t=now; v->t_us=now;
    v->dt_us=(unsigned)(fwm.dt<50000 ? 100000 : fwm.dt>500000 ? 500000 : fwm.dt);
    if(++fwm.seen%128==0) {
        char s[120]; int n=0; float sum=0;
        for(int f=0;f<11 && n<(int)sizeof(s)-8;f++) {
            float sk=fwm.perr[f]>1e-9f ? 1-fwm.err[f]/fwm.perr[f] : 0;
            sum+=sk; n+=snprintf(s+n,sizeof(s)-n," %+.2f",sk);
        }
        ESP_LOGI("spykorbe","faces world model skill vs persistence:%s mean=%+.2f step=%ums",s,sum/11,v->dt_us/1000);
    }
}
"""),
 ("        if(us>peak) peak=us;\n        xQueueOverwrite(frames,&out);\n",
  "        if(us>peak) peak=us;\n        faces_step(&out);   /* s3_18.py 19/12 e */\n        xQueueOverwrite(frames,&out);\n"),
 ("    xQueuePeek(frames,&view,0);\n}\n#else\nstatic void submit(const float *u) { orb_step(&brain,u); snapshot(&view); }",
  "    xQueuePeek(frames,&view_ui,0);   /* s3_18.py 19/12 e: the render task takes its own */\n}\n#else\nstatic void submit(const float *u) { orb_step(&brain,u); snapshot(&view); view_ui=view; }"),
 ("for(unsigned f=0;f<11;f++) activity+=view.rates[f];", "for(unsigned f=0;f<11;f++) activity+=view_ui.rates[f];"),
 ("angle+=dt*(sqrtf(view.potential)+3.f*sqrtf(activity/11.f));", "angle+=dt*(sqrtf(view_ui.potential)+3.f*sqrtf(activity/11.f));"),
 ("    grid=grid_mem[orb_gd];\n    orb_fill(grid);\n",
  "    xQueuePeek(frames,&view,0);   /* s3_18.py 19/12 e: this frame's neuron state, whole (S3: worker) */\n    grid=grid_mem[orb_gd];\n    orb_fill(grid);\n"),
 ("void muse_pixel_render(const muse_pose_t *pose) {\n",
  "static unsigned ui_ticks, ui_gap_sum, ui_gap_max;   /* s3_18.py 19/12 e: the UI loop's own pace */\n"
  "void muse_pixel_render(const muse_pose_t *pose) {\n"
  "    { static int64_t prev; int64_t n=esp_timer_get_time();\n"
  "      if(prev) { unsigned g=(unsigned)(n-prev); ui_gap_sum+=g; if(g>ui_gap_max) ui_gap_max=g; ui_ticks++; }\n"
  "      prev=n; }\n"),
 ("        report_at=t0+10000000LL; frames=cost_sum=cost_max=0; orb_scale_us=0;\n",
  "        if(report_at && ui_ticks) ESP_LOGI(\"spykorbe\",\"ui: %u ticks/10s, interval avg=%uus max=%uus, scale %uus/tick\",\n"
  "                                     ui_ticks,ui_gap_sum/ui_ticks,ui_gap_max,orb_scale_us/ui_ticks);\n"
  "        ui_ticks=ui_gap_sum=ui_gap_max=0;\n"
  "        report_at=t0+10000000LL; frames=cost_sum=cost_max=0; orb_scale_us=0;\n"),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, (_p.count(_a), _a[:70])
    _p = _p.replace(_a, _b)
px.write_text(_p)

_t = sc.read_text()
_rep = [
 ("static void facet(const OrbPoint *v,int f,int front) {\n",
  "static float face_r[11], face_s[11];   /* s3_18.py 19/12 e: the faces' rates on the predicted path, and surprise */\n"
  "static void facet(const OrbPoint *v,int f,int front) {\n"),
 ("    float strength=sqrtf(view.rates[f]);\n", "    float strength=sqrtf(face_r[f]);\n"),
 ("        ray(v[p[j]],v[p[(j+1)%count]],c,front?184+100*strength:66);\n",
  "        ray(v[p[j]],v[p[(j+1)%count]],c,front?184+100*strength+(int)(50*face_s[f]):66+(int)(30*face_s[f]));\n"),
 ("        drift[f]=.055f*sqrtf(view.rates[f]);\n",
  "        {   /* s3_18.py 19/12 e: from the last real step toward the world model's prediction, in step time */\n"
  "            float tau=view.dt_us ? (float)(esp_timer_get_time()-view.t_us)/view.dt_us : 0;\n"
  "            tau=tau<0 ? 0 : tau>1 ? 1 : tau;\n"
  "            float r=view.rates[f]+tau*(view.pred[f]-view.rates[f]);\n"
  "            face_r[f]=r<0 ? 0 : r; face_s[f]=view.surprise[f];\n"
  "            drift[f]=.14f*sqrtf(face_r[f]);\n"
  "        }\n"),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, (_t.count(_a), _a[:70])
    _t = _t.replace(_a, _b)
sc.write_text(_t)
print('s3_18: faces driven by the SNN and the faces world model (predicted path between steps, surprise on edges); UI pace logged')
