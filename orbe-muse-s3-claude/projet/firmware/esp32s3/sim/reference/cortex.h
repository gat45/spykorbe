#pragma once
#include "model.h"
#include <math.h>
#include <string.h>

typedef struct {
    float v, a, x, y;
    uint8_t refractory, spike, precision, stable;
} OrbCell;

typedef struct {
    OrbCell cell[200];
    float rates[11], feature[16], pred[4], w[4][16], loss;
    unsigned samples;
} OrbNet;

typedef struct {
    OrbNet net[2];
    unsigned phase, large, pulse;
} Orb;

static inline float orb_clip(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }

// Packed banks in flash. A cell selects one bank for all incoming weights.
static inline float orb_weight(unsigned k, unsigned p) {
    static const uint16_t *const bank[] = {orb_q2,orb_q4,orb_q8,orb_q16};
    static const float scale[] = {ORB_SCALE,ORB_SCALE/7,ORB_SCALE/127,ORB_SCALE/32767};
    unsigned bits=2u<<p, sign=1u<<(bits-1), bit=k*bits;
    int q=(bank[p][bit>>4]>>(bit&15)) & (2*sign-1);
    return ((q^(int)sign)-(int)sign)*scale[p];
}

static inline float orb_current(unsigned i, unsigned p, const float *u, const uint8_t *prev) {
    float x=0;
    for(unsigned j=0;j<4;j++) x+=u[j]*orb_weight(i*4+j,p);
    for(unsigned k=orb_offset[i];k<orb_offset[i+1];k++)
        if(prev[orb_source[k]]) x+=orb_weight(800+k,p);
    return x;
}

static inline void orb_run(OrbNet *net, unsigned n, const float *u) {
    unsigned count[11]={0}, hits[11]={0};
    uint8_t prev[200]={0};
    for(unsigned i=0;i<n;i++) count[orb_face[i]]++;
    for(unsigned t=0;t<5;t++) {
        for(unsigned i=0;i<n;i++) prev[i]=net->cell[i].spike;
        for(unsigned i=0;i<n;i++) {
            OrbCell *z=&net->cell[i];
            unsigned kind=orb_kind[i];
            float base=orb_decay[i]*.01f*z->v;
            if(kind==2) {
                z->x=.72f*z->x+.24f*prev[i];
                z->y=.96f*z->y-.07f*prev[i];
                base+=z->x+z->y;
            } else if(kind==3) {
                base=.83091f*z->v-.37106f*z->x;
                z->x=.37106f*z->v+.83091f*z->x;
            }
            z->a*=.95f;
            float threshold=1+z->a;
            float v=base+orb_current(i,z->precision,u,prev);
            // Probe one fifth of the cells per tick against the INT16 bank.
            if(i%5==t && !z->refractory) {
                float ref=base+orb_current(i,3,u,prev);
                float tol=.002f+.12f*fabsf(ref-threshold);
                if(fabsf(ref-v)>tol || (ref>=threshold)!=(v>=threshold)) {
                    if(z->precision<3) z->precision++;
                    z->stable=0;
                    v=ref;
                } else if(z->precision && ++z->stable>=8) {
                    float trial=base+orb_current(i,z->precision-1,u,prev);
                    if(fabsf(ref-trial)<tol*.5f && (trial>=threshold)==(ref>=threshold))
                        z->precision--;
                    z->stable=0;
                }
            }
            z->spike=!z->refractory && v>=threshold;
            z->v=(z->spike || z->refractory)?0:fmaxf(-8,fminf(8,v));
            if(z->refractory) z->refractory--;
            if(z->spike) {
                z->refractory=2;
                if(kind==1) z->a+=.2f;
                hits[orb_face[i]]++;
            }
        }
    }
    // Predict the next input. Score the previous forecast before updating it.
    float norm=.01f;
    for(int k=0;k<16;k++) norm+=net->feature[k]*net->feature[k];
    if(net->samples) for(int j=0;j<4;j++) {
        float e=u[j]-net->pred[j];
        net->loss+=e*e;
        for(int k=0;k<16;k++) net->w[j][k]+=.2f*e*net->feature[k]/norm;
    }
    net->feature[0]=1;
    for(int f=0;f<11;f++)
        net->feature[f+1]=net->rates[f]=(float)hits[f]/(5*count[f]);
    for(int j=0;j<4;j++) net->feature[12+j]=net->pred[j];
    for(int j=0;j<4;j++) {
        float sum=0;
        for(int k=0;k<16;k++) sum+=net->feature[k]*net->w[j][k];
        net->pred[j]=orb_clip(sum);
    }
    net->samples=1;
}

static inline void orb_step(Orb *o, const float *u) {
    if(o->pulse) o->pulse--;
    unsigned other=1-o->large;
    orb_run(&o->net[o->large],100+100*o->large,u);
    // Compare on identical inputs for 32 of 128 frames, after 8 warm-up frames.
    if(o->phase>=88) {
        if(o->phase==88) {
            o->net[other]=o->net[o->large];
            memset(o->net[other].cell+100,0,100*sizeof(OrbCell));
        }
        orb_run(&o->net[other],100+100*other,u);
    }
    if(o->phase==95) o->net[0].loss=o->net[1].loss=0;
    if(++o->phase==128) {
        float small=o->net[0].loss, big=o->net[1].loss;
        if(!o->large && big<small*.98f) { o->large=1; o->pulse=8; }
        else if(o->large && small<=big*1.005f) o->large=0;
        o->phase=0;
    }
}
