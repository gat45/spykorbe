// Babble voice for the talking Orbe: every character of the text becomes a short sound,
// 16 kHz signed mono. Vowels: a sawtooth at pitch f0 through two resonators (F1, F2).
// Fricatives: filtered noise. Plosives: a gap then a burst. Spaces and punctuation: pauses.
// No words, only the rhythm and colour of a sentence. Pure C, no heap.
#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>

enum { VOX_RATE=16000, VOX_RAMP=80 };   // 5 ms fade in and out

typedef struct { float b0,a1,a2,y1,y2; } vox_res;

typedef struct {
    unsigned left,len,gap;   // samples left / total in this sound; leading silence (plosives)
    int noise;               // 0 voiced, 1 noise, 2 voiced + noise
    float amp,f0,phase,base;
    vox_res r1,r2;
    unsigned rng;
} vox_t;

static inline void vox_tune(vox_res *r,float f,float bw) {
    float rad=expf(-3.14159265f*bw/VOX_RATE), th=6.2831853f*f/VOX_RATE;
    r->a1=2*rad*cosf(th);
    r->a2=-rad*rad;
    r->b0=(1-rad)*1.4f;
}

static inline float vox_run(vox_res *r,float x) {
    float y=r->b0*x+r->a1*r->y1+r->a2*r->y2;
    r->y2=r->y1;
    r->y1=y;
    return y;
}

static inline float vox_rand(vox_t *v) {
    v->rng=v->rng*1664525u+1013904223u;
    return (v->rng>>8)*(1.f/8388608)-1;   // -1..1
}

static inline void vox_start(vox_t *v,float base_hz,unsigned seed) {
    memset(v,0,sizeof(*v));
    v->base=base_hz;
    v->rng=seed|1;
}

static inline void vox_set(vox_t *v,unsigned ms,int noise,float f1,float f2,float amp,unsigned gap_ms) {
    v->len=v->left=ms*VOX_RATE/1000;
    v->gap=gap_ms*VOX_RATE/1000;
    v->noise=noise;
    v->amp=amp;
    vox_tune(&v->r1,f1,noise==1?f1*.5f:90);
    vox_tune(&v->r2,f2,noise==1?f2*.3f:140);
    v->r1.y1=v->r1.y2=v->r2.y1=v->r2.y2=0;
}

static inline unsigned vox_lower(unsigned c) {
    if(c>='A' && c<='Z') return c+32;
    if(c>=0xC0 && c<0xDF && c!=0xD7) return c+32;
    return c;
}

// Pick the sound for text[*i] (Latin-1) and step *i past what it covers.
static inline void vox_next(vox_t *v,const uint8_t *text,int len,int *i) {
    unsigned c=vox_lower(text[*i]), d=*i+1<len?vox_lower(text[*i+1]):0;
    (*i)++;
    float jitter=1+.09f*vox_rand(v);
    v->f0=v->base*jitter;
    if(d=='?') v->f0*=1.25f;   // questions rise
    float f1=0,f2=0;
    switch(c) {
    case 'a': case 0xE0: case 0xE2:
        if(d=='i') { f1=530; f2=1850; (*i)++; }
        else if(d=='u') { f1=450; f2=850; (*i)++; }
        else { f1=730; f2=1100; }
        break;
    case 'e': f1=480; f2=1550; if(d=='u') { f1=380; f2=1500; (*i)++; } break;
    case 0xE9: f1=390; f2=2300; break;
    case 0xE8: case 0xEA: case 0xEB: f1=530; f2=1850; break;
    case 'i': case 0xEE: case 0xEF: case 'y': f1=280; f2=2300; break;
    case 'o': case 0xF4:
        if(d=='u' || d==0xF9 || d==0xFB) { f1=300; f2=870; (*i)++; } else { f1=460; f2=860; }
        break;
    case 'u': case 0xF9: case 0xFB: case 0xFC: f1=250; f2=1750; break;
    }
    if(f1) { vox_set(v,95,0,f1,f2,1,0); return; }
    switch(c) {
    case 's': case 'z': case 0xE7: case 'x': vox_set(v,55,c=='z'?2:1,4800,6200,.35f,0); return;
    case 'c': if(d=='h') { (*i)++; vox_set(v,60,1,2400,3200,.4f,0); return; }
              if(d=='e' || d=='i' || d==0xE9 || d==0xE8) { vox_set(v,55,1,4800,6200,.35f,0); return; }
              vox_set(v,35,1,1800,2400,.6f,20); return;
    case 'f': case 'v': vox_set(v,50,c=='v'?2:1,2800,4000,.25f,0); return;
    case 'j': case 'g':
        if(c=='j' || d=='e' || d=='i') { vox_set(v,55,2,2400,3200,.35f,0); return; }
        vox_set(v,35,1,1800,2400,.6f,20); return;
    case 'k': case 'q': vox_set(v,35,1,1800,2400,.6f,20); return;
    case 'p': case 'b': vox_set(v,30,1,700,1200,.6f,20); return;
    case 't': case 'd': vox_set(v,30,1,3200,4200,.6f,20); return;
    case 'm': case 'n': vox_set(v,55,0,260,1100,.45f,0); return;
    case 'l': vox_set(v,50,0,360,1300,.55f,0); return;
    case 'r': vox_set(v,45,2,900,1400,.35f,0); return;
    case 'h': vox_set(v,10,0,300,900,0,0); return;
    case ' ': vox_set(v,60,0,300,900,0,0); return;
    case ',': case ';': case ':': vox_set(v,160,0,300,900,0,0); return;
    case '.': case '!': case '?': vox_set(v,320,0,300,900,0,0); return;
    default: vox_set(v,40,0,300,900,0,0); return;
    }
}

// Render n samples (n <= v->left) of the current sound.
static inline void vox_render(vox_t *v,int16_t *out,unsigned n) {
    for(unsigned k=0;k<n;k++,v->left--) {
        unsigned pos=v->len-v->left;
        float s=0;
        if(v->amp>0 && pos>=v->gap) {
            unsigned in=pos-v->gap, body=v->len-v->gap;
            float env=1;
            if(in<VOX_RAMP) env=(float)in/VOX_RAMP;
            if(v->left<VOX_RAMP) env*=(float)v->left/VOX_RAMP;
            float x=0;
            if(v->noise!=1) {
                v->phase+=v->f0/VOX_RATE;
                if(v->phase>=1) v->phase-=1;
                x=1-2*v->phase;
            }
            if(v->noise) x=x*.5f+vox_rand(v)*(v->noise==1?1.f:.6f);
            float y=vox_run(&v->r1,x)+.6f*vox_run(&v->r2,x);
            if(body>0 && v->noise==1 && v->gap) env*=1-(float)in/body;   // burst decays
            s=y*env*v->amp;
        }
        s*=5000;
        if(s>30000) s=30000;
        if(s<-30000) s=-30000;
        out[k]=(int16_t)s;
    }
}
