
# Orbe visuals (19/12): three layers turning their own way, a wave from the centre at each burst of
# spikes (inward while Muse listens), a glow that follows Muse's voice level (the Orbe's mouth),
# 25 fps drawing while the neurons stay at 10 Hz, and a bilinear enlargement of the 192 px grid.
# The governor's lean level (calls, low RAM) falls back to 10 Hz drawing and the plain enlargement.
sc = av / 'scene.h'
edit(sc, 'static inline void light_at(int x,int y,uint16_t c,unsigned alpha) {', '''/* s3_18.py visuals: set by muse_pixel_render each frame. A silent cortex still stays still. */
static float orb_speed, orb_spin2, orb_spin3, orb_voice, orb_wave[4];
static int orb_inward;
static OrbPoint project_tilt(float x,float y,float z,float co,float si,float ct,float st) {
    return project(x,y*ct-z*st,y*st+z*ct,co,si);
}
static inline void light_at(int x,int y,uint16_t c,unsigned alpha) {''')
edit(sc, 'static void scene(float angle) {\n', '''static void ring(int r,uint16_t c,unsigned a) {   /* s3_18.py: one-pixel circle around the centre */
    if(r<2 || !a) return;
    int bound=(int)(r*.70710678f)+1;
    for(int y=0;y<=bound;y++) {
        int x=(int)roundf(sqrtf((float)(r*r-y*y)));
        light_at(96+x,94+y,c,a); light_at(96-x,94+y,c,a); light_at(96+x,94-y,c,a); light_at(96-x,94-y,c,a);
        light_at(96+y,94+x,c,a); light_at(96-y,94+x,c,a); light_at(96+y,94-x,c,a); light_at(96-y,94-x,c,a);
    }
}
static void scene(float angle) {
    float co2=cosf(orb_spin2),si2=sinf(orb_spin2),co3=cosf(orb_spin3),si3=sinf(orb_spin3);
''')
edit(sc, '            unsigned a=(unsigned)(d*d)/420000u;\n',
         '            unsigned a=(unsigned)(d*d)/420000u*(256+(unsigned)(orb_voice*200))/256;   /* s3_18.py: breathes with the voice */\n')
edit(sc, 'halo[i]=project(p[0]/27.f,p[1]/27.f,p[2]/27.f,co,si);',
         'halo[i]=project_tilt(p[0]/27.f,p[1]/27.f,p[2]/27.f,co2,si2,.97f,-.24f);   /* s3_18.py: counter-rotating cloud */')
edit(sc, 'nodes[i]=project(.62f*anchors[i][0],.62f*anchors[i][1],.62f*anchors[i][2],co,si);',
         'nodes[i]=project_tilt(.62f*anchors[i][0],.62f*anchors[i][1],.62f*anchors[i][2],co3,si3,.88f,.47f);   /* s3_18.py: tilted, faster */')
edit(sc, '    if(view.pulse) {\n        int radius=92-6*view.pulse;', '''    /* s3_18.py: spike waves, brightest near the centre, fading as they reach the rim. */
    for(int k=0;k<4;k++) if(orb_wave[k]>0) {
        int r=(int)orb_wave[k];
        unsigned a=(unsigned)(170*(1-orb_wave[k]/97.f));
        ring(r-1,color[dominant],a/2); ring(r,color[dominant],a); ring(r+1,color[dominant],a/2);
        ring(r,0xffff,a/3);
    }
    /* s3_18.py: Muse's voice level as a halo at the rim (the other faces move a mouth). */
    if(orb_voice>.03f) {
        int r=74+(int)(16*orb_voice);
        unsigned a=(unsigned)(40+170*orb_voice);
        for(int k=-3;k<=3;k++) ring(r+k,color[dominant],a*(4-(k<0?-k:k))/4);
        ring(r,0xffff,a/2);
    }
    if(view.pulse) {
        int radius=92-6*view.pulse;''')

edit(px, '    if(!dirty && sleeping==off && (sleeping || !tick)) return;\n', '''    static float frame_t=-1;   /* s3_18.py: drawing at 25 fps, neuron steps unchanged */
    int frame=orb_budget_ok && (pose->t-frame_t>=.035f || pose->t<frame_t);
    if(!dirty && sleeping==off && (sleeping || !(tick || frame))) return;
''')
edit(px, '    if(sleeping) { last=-1; return; }\n', '    if(sleeping) { last=-1; frame_t=-1; return; }\n')
edit(px, '''        angle+=dt*(sqrtf(view.potential)+3.f*sqrtf(activity/11.f));
        if(angle>6.283185f) angle-=6.283185f;
    }
    scene(angle);
}''', '''        (void)dt;
        orb_speed=sqrtf(view.potential)+3.f*sqrtf(activity/11.f);
        static float wave_t=-1;
        unsigned spikes=0;
        for(unsigned i=0;i<view.n;i++) spikes+=view.active[i]!=0;
        if(spikes>=2+view.n/25 && (pose->t-wave_t>=.25f || pose->t<wave_t)) {   /* a burst: one wave */
            for(int k=0;k<4;k++) if(orb_wave[k]<=0) { orb_wave[k]=orb_inward?95.f:8.f; break; }
            wave_t=pose->t;
        }
    }
    float fdt=frame_t<0 || pose->t<frame_t ? 0 : fminf(.2f,pose->t-frame_t);
    frame_t=pose->t;
    angle+=fdt*orb_speed;           if(angle>6.283185f) angle-=6.283185f;
    orb_spin2-=fdt*.7f*orb_speed;   if(orb_spin2<0) orb_spin2+=6.283185f;
    orb_spin3+=fdt*1.3f*orb_speed;  if(orb_spin3>6.283185f) orb_spin3-=6.283185f;
    float voice=pose->mode==MUSE_MODE_SPEAKING || pose->mode==MUSE_MODE_LISTENING ? orb_clip(pose->level) : 0;
    orb_voice+=(voice-orb_voice)*fminf(1.f,fdt*12.f);
    orb_inward=pose->mode==MUSE_MODE_LISTENING;
    for(int k=0;k<4;k++) if(orb_wave[k]>0) {
        orb_wave[k]+=(orb_inward?-110.f:110.f)*fdt;
        if(orb_wave[k]>96 || orb_wave[k]<6) orb_wave[k]=0;
    }
    int64_t t0=esp_timer_get_time();
    scene(angle);
    static unsigned frames, cost_sum, cost_max;
    static int64_t report_at;
    unsigned cost=(unsigned)(esp_timer_get_time()-t0);
    frames++; cost_sum+=cost; if(cost>cost_max) cost_max=cost;
    if(t0>=report_at) {
        if(report_at) ESP_LOGI("spykorbe","draw: %u frames/10s scene avg=%uus max=%uus scale=%uus/s%s",
                               frames,cost_sum/frames,cost_max,orb_scale_us/10,orb_budget_ok?" smooth":" plain");
        report_at=t0+10000000LL; frames=cost_sum=cost_max=0; orb_scale_us=0;
    }
}''')
edit(px, 'static int mapped_px;\n', '''static int mapped_px;
static ORB_RAM uint8_t lerp_at[512], lerp_w[512];   /* s3_18.py: bilinear geometry, set with the size */
static volatile unsigned orb_scale_us;
''')
edit(px, '    for(int i=0;i<size_px;i++) sample_at[i]=(i*192)/size_px;\n', '''    for(int i=0;i<size_px;i++) sample_at[i]=(i*192)/size_px;
    for(int i=0;i<size_px;i++) {
        float s=(i+.5f)*192.f/size_px-.5f;
        int lo=s<0 ? 0 : (int)s;
        if(lo>191) lo=191;
        int w=(int)((s-lo)*32+.5f);
        lerp_at[i]=(uint8_t)lo; lerp_w[i]=(uint8_t)(w<0 ? 0 : w>31 ? 31 : w);
    }
''')
edit(px, '    if(!orb_enabled) { muse_face_scale(dst,stride_px,x0,x1,y0,y1); return; }\n', '''    if(!orb_enabled) { muse_face_scale(dst,stride_px,x0,x1,y0,y1); return; }
    if(orb_budget_ok && size_px==mapped_px && x0>=0 && y0>=0 && x1<size_px && y1<size_px) {
        int64_t t0=esp_timer_get_time();   /* s3_18.py: bilinear, RGB565 spread over 32 bits */
        for(int y=y0;y<=y1;y++,dst+=stride_px) {
            int r0=lerp_at[y],r1=r0<191?r0+1:191;
            unsigned wy=lerp_w[y];
            const uint16_t *a=grid+r0*192,*b=grid+r1*192;
            for(int x=x0;x<=x1;x++) {
                int c0=lerp_at[x],c1=c0<191?c0+1:191;
                unsigned wx=lerp_w[x];
                uint32_t p=(a[c0]|((uint32_t)a[c0]<<16))&0x07E0F81Fu, q=(a[c1]|((uint32_t)a[c1]<<16))&0x07E0F81Fu;
                uint32_t r=(b[c0]|((uint32_t)b[c0]<<16))&0x07E0F81Fu, s=(b[c1]|((uint32_t)b[c1]<<16))&0x07E0F81Fu;
                uint32_t top=((p*(32-wx)+q*wx)>>5)&0x07E0F81Fu, bot=((r*(32-wx)+s*wx)>>5)&0x07E0F81Fu;
                uint32_t v=((top*(32-wy)+bot*wy)>>5)&0x07E0F81Fu;
                dst[x-x0]=(uint16_t)(v|(v>>16));
            }
        }
        orb_scale_us+=(unsigned)(esp_timer_get_time()-t0);
        return;
    }
''')
print('s3_18: Orbe layers counter-rotate, spike waves, voice halo, 25 fps drawing, bilinear enlargement')
