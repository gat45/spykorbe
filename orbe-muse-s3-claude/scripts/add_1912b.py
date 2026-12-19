
# 19/12 b. Measured on the board (cap-burst): per frame scene 14.4 ms, particle cloud 20.2 ms, links 3.1,
# anchors 1.0, enlargement ~19 ms, all one after the other on Muse's UI thread (~12 fps).
# This board takes Muse's full layout (log "UI up: 368x448, 320 px Muse"), not the home one: the
# 352 px size and the centring go there. Crisp centres: the scene lists each particle's centre and the
# bilinear scaler stamps them at screen resolution, so they stay sharp after the x1.83 enlargement.
# The cloud: maths in one pass (phasors, no sinf/powf per particle), glows in row order. One world
# model: forecast.h's three channels are a subset of wm's (gov.h), it stops on this board.

# ---- Layout: Muse's full layout on this board.
edit(ui, '    s_dy = (s_h - 466) / 2;\n', '''#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    if (!s_small && s_w >= 360) s_canvas_px = 352;   /* s3_18.py 19/12: full layout here (it gave 320): the Orbe gets 352 */
#endif
    s_dy = (s_h - 466) / 2;
''')
edit(ui, '    s_big_y = s_small ? 0 : art_bottom - (s_canvas_px / 2 - ART_BLANK_ROWS * (s_canvas_px / MUSE_PX_W));\n',
     '''    s_big_y = s_small ? 0 : art_bottom - (s_canvas_px / 2 - ART_BLANK_ROWS * (s_canvas_px / MUSE_PX_W));
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
    if (!s_small) s_big_y = s_canvas_px / 2 - 94 * s_canvas_px / 192;   /* s3_18.py 19/12: the Orbe's centre on the ring's (the screen's) */
#endif
''')

# ---- Pixel count (cost per pixel) in light_at.
edit(sc, '    if((unsigned)x>=192 || (unsigned)y>=192 || !alpha) return;   /* s3_18.py: all rows (home layout, no meter) */\n',
     '    if((unsigned)x>=192 || (unsigned)y>=192 || !alpha) return;   /* s3_18.py: all rows (home layout, no meter) */\n    orb_px_n++;\n')
edit(sc, 'static inline void light_at(int x,int y,uint16_t c,unsigned alpha) {\n',
     'static uint32_t orb_px_n;   /* s3_18.py: grid pixels blended, for the cost log */\nstatic inline void light_at(int x,int y,uint16_t c,unsigned alpha) {\n')

# ---- Crisp centres, listed by the scene, stamped by the scaler.
edit(sc, 'static uint32_t orb_sec_us[6];', r"""/* s3_18.py 19/12: crisp centres. The scene lists each particle's centre (core_add); the bilinear
   scaler stamps them at screen resolution after the enlargement (core_row). Two lists: the scaler
   reads the one published last. Without the smooth scaler (lean), core_add draws into the grid. */
typedef struct { int16_t x, y; uint16_t c; uint8_t a, r; } OrbCore;
enum { CORE_MAX=1536, CORE_BANDS=64 };
static ORB_RAM OrbCore core_tmp[CORE_MAX], core_buf[3][CORE_MAX];   /* one list per frame grid */
static uint16_t core_band[3][CORE_BANDS+1];
static unsigned core_tmp_n, core_drop, core_sum, orb_px_cloud;
static volatile int core_front=-1;   /* the list of the frame on screen (-1: none) */
static volatile int orb_gd=1;        /* the frame grid being drawn (muse_pixel.c) */
static int core_on;
static void core_add(float gx,float gy,uint16_t c,unsigned a,int r) {
    if(!a) return;
    if(!core_on) { light_at((int)gx,(int)gy,c,a); return; }
    if(core_tmp_n>=CORE_MAX) { core_drop++; return; }
    int px=mapped_px>0 ? mapped_px : 352;
    int x=(int)(gx*px*(1.f/192)+.5f), y=(int)(gy*px*(1.f/192)+.5f);
    if(x<-2 || y<-2 || x>=px+2 || y>=px+2) return;
    if(r<0) r=0;
    if(r>2) r=2;
    core_tmp[core_tmp_n++]=(OrbCore){(int16_t)x,(int16_t)y,c,(uint8_t)(a>255 ? 255 : a),(uint8_t)r};
}
static void core_publish(int b) {   /* counting sort by 8-row band of the top row, into frame b's list */
    static unsigned cnt[CORE_BANDS], pos[CORE_BANDS];
    uint16_t *band=core_band[b];
    memset(cnt,0,sizeof cnt);
    for(unsigned i=0;i<core_tmp_n;i++) { int top=core_tmp[i].y-core_tmp[i].r, k=top<0 ? 0 : top>>3; cnt[k<CORE_BANDS ? k : CORE_BANDS-1]++; }
    band[0]=0;
    for(int k=0;k<CORE_BANDS;k++) { band[k+1]=band[k]+cnt[k]; pos[k]=band[k]; }
    for(unsigned i=0;i<core_tmp_n;i++) {
        int top=core_tmp[i].y-core_tmp[i].r, k=top<0 ? 0 : top>>3;
        if(k>=CORE_BANDS) k=CORE_BANDS-1;
        core_buf[b][pos[k]++]=core_tmp[i];
    }
    core_sum+=core_tmp_n;
    core_tmp_n=0;
}
static const uint8_t core_k[3][5][5]={   /* a small disc with soft edges: one pixel, 3x3, 5x5 */
    {{0,0,0,0,0},{0,0,0,0,0},{0,0,255,0,0},{0,0,0,0,0},{0,0,0,0,0}},
    {{0,0,0,0,0},{0,60,150,60,0},{0,150,255,150,0},{0,60,150,60,0},{0,0,0,0,0}},
    {{0,40,90,40,0},{40,170,230,170,40},{90,230,255,230,90},{40,170,230,170,40},{0,40,90,40,0}}};
static void core_row(uint16_t *dst,int y,int x0,int x1,int f) {   /* additive, saturating, one screen row */
    const OrbCore *cb=core_buf[f];
    const uint16_t *band=core_band[f];
    for(int bb=(y>>3)-1;bb<=(y>>3);bb++) {
        if(bb<0 || bb>=CORE_BANDS) continue;
        for(unsigned i=band[bb];i<band[bb+1];i++) {
            const OrbCore *q=&cb[i];
            int r=q->r, dy=y-q->y;
            if(dy<-r || dy>r) continue;
            const uint8_t *k=core_k[r][dy+2];
            unsigned cr=q->c>>11, cg=(q->c>>5)&63, cl=q->c&31;
            for(int dx=-r;dx<=r;dx++) {
                int x=q->x+dx;
                if(x<x0 || x>x1) continue;
                unsigned w=k[dx+2]*q->a;
                if(!w) continue;
                uint16_t *p=&dst[x-x0], o=*p;
                unsigned rr=(o>>11)+((cr*w)>>16), gg=((o>>5)&63)+((cg*w)>>16), bl=(o&31)+((cl*w)>>16);
                *p=(uint16_t)(((rr>31 ? 31 : rr)<<11)|((gg>63 ? 63 : gg)<<5)|(bl>31 ? 31 : bl));
            }
        }
    }
}
static uint32_t orb_sec_us[8];""")
_t = sc.read_text()
_t = _t.replace('static uint32_t orb_sec_us[8]; ', 'static uint32_t orb_sec_us[8];   /* 6: cloud maths, 7: unused */ ', 1)
# Bursts, corona, links, anchors, pulse: their white centres become crisp centres.
_rep = [
 ("            light_at(x,y,0xffff,a*3/4);\n", "            core_add((float)x,(float)y,0xffff,a*3/4,s>1.05f ? 1 : 0);\n"),
 ("        light_at(x,y,0xffff,a/2);\n", "        core_add((float)x,(float)y,0xffff,a/2,0);\n"),
 ("            light_at((int)x,(int)y,0xffff,(unsigned)(180*v));\n", "            core_add(x,y,0xffff,(unsigned)(180*v),1);\n"),
 ("        light_at((int)P[i].x,(int)P[i].y,0xffff,(unsigned)(255*(.3f+f*a*.65f)));\n",
  "        core_add(P[i].x,P[i].y,0xffff,(unsigned)(255*(.3f+f*a*.65f)),hub ? 2 : 1);\n"),
 ("            shine((int)px[i],(int)py[i],(int)sz+1,0xffff,a);\n",
  "            shine((int)px[i],(int)py[i],(int)sz,0xffff,a/2);\n            core_add(px[i],py[i],0xffff,a,sz>1.6f ? 2 : 1);\n"),
 ("            light_at((int)px[i],(int)py[i],c,a);\n", "            core_add(px[i],py[i],c,a,0);\n"),
 ("        light_at((int)(px[r]+(px[i]-px[r])*f),(int)(py[r]+(py[i]-py[r])*f),0xffff,(unsigned)(200*pa[i]));\n",
  "        core_add(px[r]+(px[i]-px[r])*f,py[r]+(py[i]-py[r])*f,0xffff,(unsigned)(200*pa[i]),0);\n"),
 # One pass over the neurons: anchors' activity and the pulse detector's count.
 ("    float target[20]={0}; unsigned cnt[20]={0};\n    for(unsigned i=0;i<view.n;i++) { target[i%20]+=view.active[i]?1.f:view.charge[i]/400.f; cnt[i%20]++; }\n",
  "    float target[20]={0}; unsigned cnt[20]={0}, fired=0;\n    for(unsigned i=0;i<view.n;i++) { target[i%20]+=view.active[i]?1.f:view.charge[i]/400.f; cnt[i%20]++; fired+=view.active[i]!=0; }   /* 19/12: one pass */\n"),
 ("    { static float last=-100, ema; unsigned fired=0;   /* 19/12: a pulse when spikes burst, at most every 7 s */\n      for(unsigned i=0;i<view.n;i++) fired+=view.active[i]!=0;\n",
  "    { static float last=-100, ema;   /* 19/12: a pulse when spikes burst, at most every 7 s (fired: counted above) */\n"),
 # Constants of each particle, once.
 ("static ORB_RAM uint8_t web_k[WEB_N];\n", "static ORB_RAM uint8_t web_k[WEB_N];\nstatic ORB_RAM float web_c[WEB_N][4], web_size[WEB_N];   /* cos, sin of the phase and of 6y; size */\n"),
 ("        web_k[i]=(uint8_t)k;\n    }\n    web_ready=1;\n",
  "        web_k[i]=(uint8_t)k;\n        float ph=i*3.71f;\n        web_c[i][0]=cosf(ph); web_c[i][1]=sinf(ph); web_c[i][2]=cosf(web_p[i][1]*6); web_c[i][3]=sinf(web_p[i][1]*6);\n        web_size[i]=.8f+.4f*(.5f+.5f*sinf(i*9.71f));\n    }\n    web_ready=1;\n"),
 # Publish the centres at the end of the frame.
 ("    web_pulse(R,co,si,ct,st);\n    orb_sec_us[4]+=(uint32_t)(esp_timer_get_time()-tq);\n}",
  "    web_pulse(R,co,si,ct,st);\n    orb_sec_us[4]+=(uint32_t)(esp_timer_get_time()-tq);\n    core_publish(orb_gd);\n}"),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, (_t.count(_a), _a[:70])
    _t = _t.replace(_a, _b)
# The cloud, rewritten: pass 1 maths with phasors, insertion sort by row, pass 2 glows + crisp centres.
_s = _t.index("    for(int n=0;n<WEB_N;n++) {   /* the particle cloud")
_e = _t.index("        if(f>.75f) light_at((int)q.x,(int)q.y,0xffff,(unsigned)(200*f));\n    }\n", _s)
_e += len("        if(f>.75f) light_at((int)q.x,(int)q.y,0xffff,(unsigned)(200*f));\n    }\n")
_t = _t[:_s] + r"""    {   /* the particle cloud (19/12): maths in one pass, then glows in row order (PSRAM cache) */
        static ORB_RAM float cx[WEB_N], cy[WEB_N], cz[WEB_N], cf[WEB_N];
        static uint16_t order[WEB_N];
        static int order_ready;
        if(!order_ready) { for(int n=0;n<WEB_N;n++) order[n]=(uint16_t)n; order_ready=1; }
        float s3=sinf(t*3), c3=cosf(t*3), s37=sinf(t*3.7f), c37=cosf(t*3.7f), s16=sinf(t*1.6f), c16=cosf(t*1.6f);
        for(int n=0;n<WEB_N;n++) {
            float a=web_act[web_k[n]];
            float wave=s3*web_c[n][0]+c3*web_c[n][1], breath=s16*web_c[n][2]+c16*web_c[n][3];
            WebPoint q=web_proj(web_p[n],fminf(1.08f,1+1.3f*(.025f+a*.12f)*wave+energy*.035f*breath),co,si,ct,st,R);
            float h=.5f+.5f*(s37*web_c[n][0]+c37*web_c[n][1]);
            h*=h;
            cx[n]=q.x; cy[n]=q.y; cz[n]=q.s; cf[n]=h*h;
        }
        for(int i=1;i<WEB_N;i++) {   /* nearly sorted from the last frame */
            uint16_t v=order[i];
            float y=cy[v];
            int j=i-1;
            while(j>=0 && cy[order[j]]>y) { order[j+1]=order[j]; j--; }
            order[j+1]=v;
        }
        int64_t tm=esp_timer_get_time(); orb_sec_us[6]+=(uint32_t)(tm-tq);
        uint32_t px0=orb_px_n;
        for(int i=0;i<WEB_N;i++) {
            int n=order[i], k=web_k[n];
            float a=web_act[k], f=cf[n], s=cz[n];
            float r=(1.15f+web_size[n]*.6f+a*1.1f+f*(.65f+a*2.4f))*s*.42f;
            int gr=(int)(r*2.3f+.5f);
            if(gr<1) gr=1;
            glow((int)cx[n],(int)cy[n],gr,col[k],(unsigned)(255*(.16f+a*.22f+f*.42f)*.8f));
            core_add(cx[n],cy[n],col[k],(unsigned)(255*(.42f+a*.35f+f*.23f)),s>1.05f || f>.5f ? 2 : s>.9f ? 1 : 0);
            if(f>.75f) core_add(cx[n],cy[n],0xffff,(unsigned)(200*f),s>1.05f ? 1 : 0);
        }
        orb_px_cloud+=orb_px_n-px0;
    }
""" + _t[_e:]
sc.write_text(_t)

# ---- The scaler stamps the crisp centres after each enlarged row; the frame turns them on.
_p = px.read_text()
_rep = [
 ("        int hsrc[2]={-1,-1}, w=x1-x0+1;\n", "        int hsrc[2]={-1,-1}, w=x1-x0+1, cf=core_front;   /* s3_18.py 19/12: crisp centres list */\n"),
 ("            if(!wy || r0==r1) { memcpy(dst,top,w*sizeof(*dst)); continue; }\n",
  "            if(!wy || r0==r1) { memcpy(dst,top,w*sizeof(*dst)); if(cf>=0) core_row(dst,y,x0,x1,cf); continue; }\n"),
 ("                dst[x]=(uint16_t)(v|(v>>16));\n            }\n        }\n        orb_scale_us+=",
  "                dst[x]=(uint16_t)(v|(v>>16));\n            }\n            if(cf>=0) core_row(dst,y,x0,x1,cf);\n        }\n        orb_scale_us+="),
 ("    orb_t=pose->t;\n    scene_web(angle);", "    orb_t=pose->t;\n    core_on=orb_budget_ok && mapped_px>=192;   /* s3_18.py 19/12: crisp centres only with the smooth scaler */\n    scene_web(angle);"),
 # The cost log: parts, cloud maths, pixels per frame, centres per frame.
 ('''        if(report_at && frames) { ESP_LOGI("spykorbe","draw parts us/frame: scene=%u cloud=%u links=%u anchors=%u pulse=%u bursts=%u (bursts inside scene)",
                               (unsigned)(orb_sec_us[0]/frames),(unsigned)(orb_sec_us[1]/frames),(unsigned)(orb_sec_us[2]/frames),
                               (unsigned)(orb_sec_us[3]/frames),(unsigned)(orb_sec_us[4]/frames),(unsigned)(orb_sec_us[5]/frames));
                               memset(orb_sec_us,0,sizeof orb_sec_us); }''',
  '''        if(report_at && frames) { ESP_LOGI("spykorbe","draw parts us/frame: scene=%u cloud=%u (maths %u) links=%u anchors=%u pulse=%u bursts=%u; px/frame=%u (cloud %u) centres/frame=%u dropped=%u",
                               (unsigned)(orb_sec_us[0]/frames),(unsigned)(orb_sec_us[1]/frames),(unsigned)(orb_sec_us[6]/frames),(unsigned)(orb_sec_us[2]/frames),
                               (unsigned)(orb_sec_us[3]/frames),(unsigned)(orb_sec_us[4]/frames),(unsigned)(orb_sec_us[5]/frames),
                               (unsigned)(orb_px_n/frames),orb_px_cloud/frames,core_sum/frames,core_drop);
                               memset(orb_sec_us,0,sizeof orb_sec_us); orb_px_n=orb_px_cloud=core_sum=core_drop=0; }'''),
 # One world model: forecast.h's channels (step cost, internal, PSRAM) are wm's 0, 1 and 3.
 ("        observe_device(in.u,out.rates,us);\n",
  "#ifndef CONFIG_MUSE_BOARD_WAVESHARE_S3_18   /* s3_18.py 19/12: one world model here, wm (gov.h) */\n        observe_device(in.u,out.rates,us);\n#endif\n"),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, (_p.count(_a), _a[:70])
    _p = _p.replace(_a, _b)
px.write_text(_p)
print('s3_18: 352 px and centred in the full layout; crisp centres at screen resolution; cloud maths in one pass, row order; one world model; px/centres in the cost log')
