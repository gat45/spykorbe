#pragma once
#include "shell.h"
// Perspective camera and two-sided translucent shell, matching adaptive-canvas.
typedef struct { float x,y,z; } OrbPoint;
static OrbPoint project(float x,float y,float z,float co,float si) {
    float a=x*co-z*si,b=x*si+z*co;
    float v=.94f*y-.34117f*b,d=.34117f*y+.94f*b;
    float s=82.f/(1+d/3.8f);
    return (OrbPoint){96+s*a,94+s*v,d};
}
static inline void light_at(int x,int y,uint16_t c,unsigned alpha) {
    if((unsigned)x>=192 || (unsigned)y>=183 || !alpha) return;
    uint16_t *p=&grid[y*192+x],old=*p;
    unsigned r=(old>>11)+(((c>>11)*alpha)>>8);
    unsigned g=((old>>5)&63)+((((c>>5)&63)*alpha)>>8);
    unsigned b=(old&31)+(((c&31)*alpha)>>8);
    *p=((r>31?31:r)<<11)|((g>63?63:g)<<5)|(b>31?31:b);
}
static void shine(int x,int y,int r,uint16_t c,unsigned a) {
    int rr=r*r;
    for(int j=-r;j<=r;j++) for(int i=-r;i<=r;i++) {
        int d=rr-i*i-j*j;
        if(d>0) light_at(x+i,y+j,c,(a*d*d)/(rr*rr));
    }
}
static void ray(OrbPoint a,OrbPoint b,uint16_t c,int brightness) {
    float dx=b.x-a.x,dy=b.y-a.y;
    int horizontal=fabsf(dx)>fabsf(dy);
    int n=(int)fabsf(horizontal?dx:dy)+1;
    dx/=n;dy/=n;
    for(int i=0;i<n;i++,a.x+=dx,a.y+=dy) {
        int x=(int)a.x,y=(int)a.y;
        int k=(int)(brightness*(horizontal?a.y-y:a.x-x));
        light_at(x,y,c,brightness-k);
        light_at(x+!horizontal,y+horizontal,c,k);
    }
}
static void facet(const OrbPoint *v,int f,int front) {
    const unsigned char *p=polygons[f]+1;
    int count=p[-1],lo=192,hi=0;
    float area=0;
    for(int j=0;j<count;j++) {
        OrbPoint a=v[p[j]],b=v[p[(j+1)%count]];
        area+=a.x*b.y-a.y*b.x;
        if(a.y<lo) lo=(int)a.y;
        if(a.y>hi) hi=(int)a.y+1;
    }
    if((area<0)!=front) return;
    uint16_t c=rgb565(orb_rgb[f],1);
    float strength=sqrtf(view.rates[f]);
    for(int y=lo;y<=hi;y++) {
        float l=192,r=0;
        for(int j=0;j<count;j++) {
            OrbPoint a=v[p[j]],b=v[p[(j+1)%count]];
            if((a.y>y)==(b.y>y)) continue;
            float x=a.x+(y-a.y)*(b.x-a.x)/(b.y-a.y);
            if(x<l) l=x;
            if(x>r) r=x;
        }
        for(int x=(int)l+1;x<=r;x++) light_at(x,y,c,front?34+36*strength:17);
    }
    for(int j=0;j<count;j++)
        ray(v[p[j]],v[p[(j+1)%count]],c,front?184+100*strength:66);
}
static void scene(float angle) {
    float co=cosf(angle),si=sinf(angle),drift[11];
    static ORB_RAM OrbPoint core[18],nodes[20],halo[200];
    unsigned activity[20]={0};
    uint16_t color[11];
    int dominant=0;
    for(int f=0;f<11;f++) {
        color[f]=rgb565(orb_rgb[f],1);
        drift[f]=.055f*sqrtf(view.rates[f]);
        if(view.rates[f]>view.rates[dominant]) dominant=f;
    }
    // Intersect the three moving support planes at each exported vertex.
    for(int i=0;i<18;i++) {
        float v[3];
        for(int k=0;k<3;k++) {
            v[k]=vertices[i][k];
            for(int j=0;j<3;j++) v[k]+=inverse[i][j][k]*drift[planes[i][j]];
        }
        core[i]=project(.62f*v[0],.62f*v[1],.62f*v[2],co,si);
    }
    // Compact falloff. Keep the squared radius products in range.
    for(int y=-69;y<=69;y++) for(int x=-69;x<=69;x++) {
        int d=4900-x*x-y*y;
        if(d>0) {
            unsigned a=(unsigned)(d*d)/420000u;
            light_at(96+x,94+y,color[dominant],a);
            light_at(96+x,94+y,0xffff,a/3);
        }
    }
    // At rest there may be no spikes. Membrane potential controls the halo
    // and the selected afferent, without inventing spike or growth events.
    for(unsigned i=0;i<view.n;i++) {
        const int8_t *p=orb_pos+3*i;
        halo[i]=project(p[0]/27.f,p[1]/27.f,p[2]/27.f,co,si);
        activity[i%20]+=view.active[i];
    }
    for(unsigned i=0;i<view.n;i++) if(view.active[i] || view.charge[i]>96) {
        float strongest=0;
        int source=-1;
        for(int k=orb_offset[i];k<orb_offset[i+1];k++) {
            unsigned j=orb_source[k];
            if(j>=view.n) continue;
            float s=fabsf(orb_weight(800+k,3))*(view.active[j]?255:view.charge[j]);
            if(s>strongest) { strongest=s; source=j; }
        }
        if(source>=0) {
            ray(halo[source],halo[i],0xffff,14+(int)(strongest*.35f));
            ray(halo[source],halo[i],color[orb_face[source]],19);
        }
    }
    for(unsigned i=0;i<view.n;i++) {
        int x=(int)halo[i].x,y=(int)halo[i].y,on=view.active[i];
        uint16_t c=color[orb_face[i]];
        unsigned power=on?255:view.charge[i];
        shine(x,y,5+power/56,c,46+power/3);
        shine(x,y,2+power/128,c,189+power/3);
        light_at(x,y,0xffff,48+power*3/4);
    }
    for(int f=0;f<11;f++) facet(core,f,0);
    for(int i=0;i<20;i++) nodes[i]=project(.62f*anchors[i][0],.62f*anchors[i][1],.62f*anchors[i][2],co,si);
    for(int i=0;i<20;i++) {
        int best=-1;
        float weight=0;
        for(unsigned slot=i;slot<view.n;slot+=20) {
            for(int k=orb_offset[slot];k<orb_offset[slot+1];k++) {
                int j=orb_source[k];
                if((unsigned)j>=view.n || !view.active[j] || j%20==i) continue;
                float w=fabsf(orb_weight(800+k,3));
                if(w>weight) { weight=w; best=j; }
            }
        }
        if(best>=0) ray(nodes[best%20],nodes[i],color[orb_face[best]],59);
    }
    for(int i=0;i<20;i++) {
        int x=nodes[i].x,y=nodes[i].y;
        uint16_t c=color[orb_face[i]];
        shine(x,y,activity[i]?6:3,c,activity[i]?97:39);
        shine(x,y,2,c,230);
        light_at(x,y,0xffff,activity[i]?186:68);
    }
    for(int f=0;f<11;f++) facet(core,f,1);
    if(view.pulse) {
        int radius=92-6*view.pulse;
        int bound=(int)(radius*.70710678f);
        for(int y=-bound;y<=bound;y++) {
            int x=(int)roundf(sqrtf((float)(radius*radius-y*y)));
            for(int sign=-1;sign<=1;sign+=2) {
                shine(96+sign*x,94+y,4,color[dominant],55);
                light_at(96+sign*x,94+y,0xffff,162);
                shine(96+y,94+sign*x,4,color[dominant],55);
                light_at(96+y,94+sign*x,0xffff,162);
            }
        }
    }
}
