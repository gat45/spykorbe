
# 19/12 d. Measured with the render task (cap-pipe): render 120-128 ms a frame, 4.5-7 fps shown. Muse's UI runs
# at priority 5 pinned to one core, LVGL's draw threads at 3: the render task at 1 waited behind all of them.
# And ~67k grid pixels a frame, mostly the original scene: its falloff disc (two blends per pixel over radius
# 69, ~30k, a division each) and the 200 neurons' glows (radius 5..9, ~30k). Now: the render task at
# priority 4 on the other core; the disc cached per colour and voice level and copied row by row; shine()
# from the weight tables (no division); the neurons' outer glows smaller, their centres crisp.
# Step A fix: with a population the brain does not step, its phase stayed put (stats every step, 5 Hz log).

_t = sc.read_text()
# shine() uses glow()'s tables for radii up to 12 (same weights up to rounding).
_a = "static void shine(int x,int y,int r,uint16_t c,unsigned a) {\n"
assert _t.count(_a) == 1
_t = _t.replace(_a, "static void glow(int x,int y,int r,uint16_t c,unsigned a);\n" + _a +
                "    if(r>=1 && r<=12) { glow(x,y,r,c,a); return; }   /* s3_18.py 19/12: tables, no division per pixel */\n", 1)
# The falloff disc: cached, then copied over the cleared grid.
_s = _t.index("    // Compact falloff.")
_e = _t.index("    // At rest there may be no spikes.")
_old = _t[_s:_e]
assert "light_at(96+x,94+y,0xffff,a/10);" in _old and "orb_voice*200" in _old, _old
_t = _t[:_s] + r"""    {   /* s3_18.py 19/12: the falloff disc, cached per colour, voice level and background, copied over the
           cleared grid (same blends as before: colour a, white a/10, a = d^2/420000 breathing with the voice) */
        static ORB_RAM uint16_t fall[139*139];
        static uint32_t key=~0u;
        unsigned vq=(unsigned)(orb_voice*8+.5f);
        uint32_t k=(uint32_t)color[dominant]^(vq<<16)^((uint32_t)bg<<20)^((uint32_t)bg>>12<<28);
        if(k!=key) {
            key=k;
            unsigned boost=256+vq*25;
            uint16_t c=color[dominant];
            for(int y=-69;y<=69;y++) for(int x=-69;x<=69;x++) {
                int d=4900-x*x-y*y;
                uint16_t p=bg;
                if(d>0) {
                    unsigned a=(unsigned)(d*d)/420000u*boost/256, w=a/10;
                    unsigned r=(p>>11)+(((c>>11)*a)>>8), g=((p>>5)&63)+((((c>>5)&63)*a)>>8), b=(p&31)+(((c&31)*a)>>8);
                    r=r>31?31:r; g=g>63?63:g; b=b>31?31:b;
                    r+=(31*w)>>8; g+=(63*w)>>8; b+=(31*w)>>8;
                    p=(uint16_t)(((r>31?31:r)<<11)|((g>63?63:g)<<5)|(b>31?31:b));
                }
                fall[(y+69)*139+x+69]=p;
            }
        }
        for(int y=0;y<139;y++) memcpy(&grid[(94-69+y)*192+96-69],&fall[y*139],139*sizeof(uint16_t));
    }
""" + _t[_e:]
# The 200 neurons: smaller outer glow, crisp centre.
_rep = [
 ("        shine(x,y,5+power/56,c,46+power/3);\n", "        shine(x,y,3+power/80,c,46+power/3);   /* s3_18.py 19/12: was 5+power/56 (~30k pixels a frame) */\n"),
 ("        light_at(x,y,0xffff,48+power*3/4);\n", "        core_add(halo[i].x,halo[i].y,0xffff,48+power*3/4,on ? 1 : 0);   /* s3_18.py 19/12: crisp */\n"),
]
for _a, _b in _rep:
    assert _t.count(_a) == 1, (_t.count(_a), _a[:60])
    _t = _t.replace(_a, _b)
sc.write_text(_t)

_p = px.read_text()
_rep = [
 ("    if(xTaskCreatePinnedToCoreWithCaps(orb_render_task,\"orbr\",8192,NULL,1,&orb_rtask,tskNO_AFFINITY,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT)!=pdPASS) {\n",
  "    /* Priority 4: under Muse's UI (5), over LVGL's draw threads (3); on the core the UI is not pinned to. */\n"
  "    if(xTaskCreatePinnedToCoreWithCaps(orb_render_task,\"orbr\",8192,NULL,4,&orb_rtask,xPortGetCoreID()^1,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT)!=pdPASS) {\n"),
 ("        if(orb_pop.n) { orb_pop_step(&orb_pop,in.u); pop_snapshot(&out); } else",
  "        if(orb_pop.n) { orb_pop_step(&orb_pop,in.u); pop_snapshot(&out); if(++brain.phase>=128) brain.phase=0; } else"),
]
for _a, _b in _rep:
    assert _p.count(_a) == 1, (_p.count(_a), _a[:60])
    _p = _p.replace(_a, _b)
px.write_text(_p)
print('s3_18: render task at priority 4 on the other core; falloff disc cached; shine from tables; smaller neuron glows, crisp centres; population phase')
