
# 19/12 (photo): the single rings go, every wave is a cloud of particles flying out to the screen's
# edges; Orbe centred on Muse's ring; sharper, cheaper glows; per-part draw costs in the log.
_t = sc.read_text()
_t = _t.replace("""    for(int k=0;k<4;k++) if(orb_wave[k]>0) {
        int r=(int)orb_wave[k];
        unsigned a=(unsigned)(170*(1-orb_wave[k]/97.f));
        ring(r-1,color[dominant],a/2); ring(r,color[dominant],a); ring(r+1,color[dominant],a/2);
        ring(r,0xffff,a/3);
    }""", """    { int64_t tb=esp_timer_get_time(); orb_burst(color); orb_sec_us[5]+=(uint32_t)(esp_timer_get_time()-tb); }   /* s3_18.py 19/12: each spike wave is a particle cloud flying outward */""", 1)
_t = _t.replace("""        for(int k=-3;k<=3;k++) ring(r+k,color[dominant],a*(4-(k<0?-k:k))/4);
        ring(r,0xffff,a/2);""", """        orb_corona(r,color[dominant],a);   /* s3_18.py 19/12: sparkles, not a ring */""", 1)
_t = _t.replace("    if((unsigned)x>=192 || (unsigned)y>=183 || !alpha) return;",
                "    if((unsigned)x>=192 || (unsigned)y>=192 || !alpha) return;   /* s3_18.py: all rows (home layout, no meter) */", 1)
for _k in ("orb_burst(color)", "orb_corona(r", "y>=192 ||"):
    assert _k in _t, _k
sc.write_text(_t)

# The helpers, before scene(): fast glow (weight tables, no division per pixel), burst, corona.
edit(sc, 'static void scene(float angle) {\n    float co2=', r"""static uint32_t orb_sec_us[6];   /* s3_18.py: draw cost per part, us per 10 s: scene, cloud, links, anchors, pulse, bursts */
static uint8_t glow_w[13][25*25];   /* weight 255*(d/rr)^2 for radius 1..12, internal RAM */
static void glow(int x,int y,int r,uint16_t c,unsigned a) {   /* shine() without a division per pixel */
    if(r<1) r=1;
    if(r>12) r=12;
    uint8_t *w=glow_w[r];
    if(!w[r*(2*r+1)+r]) {
        int rr=r*r;
        for(int j=-r;j<=r;j++) for(int i=-r;i<=r;i++) { int d=rr-i*i-j*j; w[(j+r)*(2*r+1)+i+r]=d>0?(uint8_t)(255*d*d/(rr*rr)):0; }
    }
    if(x+r<0 || y+r<0 || x-r>=192 || y-r>=192) return;
    for(int j=-r;j<=r;j++) { const uint8_t *row=w+(j+r)*(2*r+1)+r; for(int i=-r;i<=r;i++) if(row[i]) light_at(x+i,y+j,c,a*row[i]>>8); }
}
static inline uint32_t orb_hash(uint32_t h) { h*=2654435761u; h^=h>>15; h*=2246822519u; h^=h>>13; return h; }
static unsigned orb_wave_id[4], orb_wave_next=1;
static void orb_burst(const uint16_t *color) {
    /* 72 particles per wave, each on its own 3D direction and speed: a cloud that spreads from the
       core and grazes the screen's edges (radius up to ~100 of 96), fading as it goes. */
    for(int k=0;k<4;k++) if(orb_wave[k]>0) {
        if(!orb_wave_id[k]) orb_wave_id[k]=orb_wave_next++;
        float w=orb_wave[k]/96.f, fade=1-w*w*.85f;
        for(int i=0;i<72;i++) {
            uint32_t h=orb_hash(orb_wave_id[k]*131u+i);
            float z=((h&1023)/511.5f-1), an=((h>>10)&1023)*.0061359f, sq=sqrtf(fmaxf(0,1-z*z));
            float sp=.55f+.5f*((h>>20)&255)/255.f, r=orb_wave[k]*sp*1.04f;
            float s=3.8f/(3.8f+z*.8f);
            int x=96+(int)(cosf(an)*sq*r*s), y=94+(int)(sinf(an)*sq*r*s);
            unsigned a=(unsigned)(230*fade*(.55f+.45f*s));
            uint16_t c=color[(h>>28)%11];
            glow(x,y,1+(int)(1.6f*s),c,a/2);
            light_at(x,y,0xffff,a*3/4);
        }
    } else orb_wave_id[k]=0;
}
static void orb_corona(int r,uint16_t c,unsigned a) {   /* the voice: twinkling sparkles around the rim */
    for(int i=0;i<56;i++) {
        uint32_t h=orb_hash(i*977u+(uint32_t)(orb_voice*40));
        float an=i*.1121997f+orb_spin2*.5f, rr=r+(int)(h&15)-7;
        int x=96+(int)(cosf(an)*rr), y=94+(int)(sinf(an)*rr);
        glow(x,y,2,c,a/2);
        light_at(x,y,0xffff,a/2);
    }
}
static void scene(float angle) {
    float co2=""")

# The page's particle cloud: sharper (smaller glow), table glow, limited swell; timers per part.
_t = sc.read_text()
_rep = [
 ("""        int gr=(int)(r*3.2f+.5f); if(gr<2) gr=2;
        shine((int)q.x,(int)q.y,gr,col[k],(unsigned)(255*(.16f+a*.22f+f*.42f)*.8f));""",
  """        int gr=(int)(r*2.3f+.5f); if(gr<1) gr=1;   /* 19/12: sharper, half the pixels */
        glow((int)q.x,(int)q.y,gr,col[k],(unsigned)(255*(.16f+a*.22f+f*.42f)*.8f));"""),
 ("WebPoint q=web_proj(web_p[n],1+1.3f*(.025f+a*.12f)*wave+energy*.035f*breath,co,si,ct,st,R);",
  "WebPoint q=web_proj(web_p[n],fminf(1.08f,1+1.3f*(.025f+a*.12f)*wave+energy*.035f*breath),co,si,ct,st,R);"),
 ("    scene(angle);   /* the Orbe as it was", "    int64_t tq=esp_timer_get_time(), tn;\n    scene(angle);   /* the Orbe as it was"),
 ("    WebPoint P[20];\n    uint16_t col[20];", "    tn=esp_timer_get_time(); orb_sec_us[0]+=(uint32_t)(tn-tq); tq=tn;\n    WebPoint P[20];\n    uint16_t col[20];"),
 ("    for(int n=0;n<WEB_N;n++) {   /* the particle cloud", "    tn=esp_timer_get_time(); orb_sec_us[2]+=(uint32_t)(tn-tq); tq=tn;\n    for(int n=0;n<WEB_N;n++) {   /* the particle cloud"),
 ("    for(int i=0;i<20;i++) {   /* the anchors;", "    tn=esp_timer_get_time(); orb_sec_us[1]+=(uint32_t)(tn-tq); tq=tn;\n    for(int i=0;i<20;i++) {   /* the anchors;"),
 ("    if(view.pulse==8 && orb_pulse_t0<0) orb_grow_req=1;", """    tn=esp_timer_get_time(); orb_sec_us[3]+=(uint32_t)(tn-tq); tq=tn;
    if(view.pulse==8 && orb_pulse_t0<0) orb_grow_req=1;
    { static float last=-100, ema; unsigned fired=0;   /* 19/12: a pulse when spikes burst, at most every 7 s */
      for(unsigned i=0;i<view.n;i++) fired+=view.active[i]!=0;
      ema+=(fired-ema)*.05f;
      if(orb_pulse_t0<0 && t-last>7 && fired>ema*1.8f+3) { orb_grow_req=.45f; last=t; }
      if(orb_pulse_t0>=0) last=t; }"""),
 ("    web_pulse(R,co,si,ct,st);\n}", "    web_pulse(R,co,si,ct,st);\n    orb_sec_us[4]+=(uint32_t)(esp_timer_get_time()-tq);\n}"),
 ("    float limit=R*1.0f;", "    float limit=R*1.22f;   /* 19/12: out to the screen edges */"),
 ("""        float d[3]; web_dir(d);
        float rad=.24f+.72f*cbrtf(web_rand()), delay=.04f+.24f*web_rand();""",
  """        float d[3]; web_dir(d);
        if(web_rand()<.6f) {   /* most somas grow where activity converges: the busiest anchors */
            int a=0; float best=-1;
            for(int j=0;j<20;j++) { float v=web_act[j]*(.6f+.4f*web_rand()); if(v>best){best=v;a=j;} }
            for(int k=0;k<3;k++) d[k]=web_anchor[a][k]+.45f*d[k];
            float m=sqrtf(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
            for(int k=0;k<3;k++) d[k]/=m;
        }
        float rad=.24f+.72f*cbrtf(web_rand()), delay=.04f+.24f*web_rand();"""),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, _a[:60]
    _t = _t.replace(_a, _b)
sc.write_text(_t)

# The parts in the draw log, then reset.
edit(px, 'orb_scale_us/10,orb_budget_ok?" smooth":" plain");', '''orb_scale_us/10,orb_budget_ok?" smooth":" plain");
        if(report_at && frames) { ESP_LOGI("spykorbe","draw parts us/frame: scene=%u cloud=%u links=%u anchors=%u pulse=%u bursts=%u (bursts inside scene)",
                               (unsigned)(orb_sec_us[0]/frames),(unsigned)(orb_sec_us[1]/frames),(unsigned)(orb_sec_us[2]/frames),
                               (unsigned)(orb_sec_us[3]/frames),(unsigned)(orb_sec_us[4]/frames),(unsigned)(orb_sec_us[5]/frames));
                               memset(orb_sec_us,0,sizeof orb_sec_us); }''')

# Centre: the scene's centre (grid 96,94) on the centre of Muse's ring (the screen's).
edit(ui, '        s_big_y = s_hg.muse_y;\n', '''        s_big_y = s_hg.muse_y;
#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18
        s_big_y = s_canvas_px / 2 - 94 * s_canvas_px / 192;   /* s3_18.py: the Orbe's centre on the ring's */
#endif
''')
print('s3_18: waves as outward particle clouds to the edges, no rings; centred on the ring; sharper glows; activity pulse; draw parts logged')
