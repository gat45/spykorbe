/* Portable, single-token KV-cache runtime. Generated header holds packed Q4,
 * scales and FP32 vectors. No heap allocation, no C6 dependencies. */
#include <math.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include "orbe_v2_weights.h"
#include "orbe_v2_runtime.h"
struct ov_context {
    unsigned pos;
    float key[OL][OT][OD],val[OL][OT][OD],snn[8];
    float x[OD],n[OD],q[OD],a[OD],tmp[OD],scores[OT],r[OE],f[OF],lo[OR],p[OP];
};
size_t ov_size(void){return sizeof(ov_context);}
size_t ov_align(void){return offsetof(struct {char x;ov_context y;},y);}
void ov_reset(ov_context *c){if(c)memset(c,0,sizeof(*c));}
static float at(const ow *w,unsigned i){
    if(w->fp)return w->fp[i];
    unsigned b=w->q[i>>1],n=(i&1)?b>>4:b&15;
    return ((int)(n^8)-8)*w->s[i>>5];
}
static void mv(const ow *w,const float *x,float *y,unsigned rows,unsigned cols){
    memset(y,0,cols*sizeof(*y));
    for(unsigned i=0;i<rows;i++){
        unsigned base=i*cols;
        for(unsigned j=0;j<cols;){
            unsigned k=base+j,n=32-k%32;if(n>cols-j)n=cols-j;
            if(w->fp){for(unsigned u=0;u<n;u++)y[j+u]+=x[i]*w->fp[k+u];}
            else {
                float a=x[i]*w->s[k>>5];
                unsigned u=0;
                if(!(k&1u))for(;u+1<n;u+=2){unsigned b=w->q[(k+u)>>1];y[j+u]+=a*((int)((b&15)^8)-8);y[j+u+1]+=a*((int)((b>>4)^8)-8);}
                for(;u<n;u++){unsigned h=k+u,b=w->q[h>>1],nib=(h&1)?b>>4:b&15;y[j+u]+=a*((int)(nib^8)-8);}
            }
            j+=n;
        }
    }
}
static void norm(const float *x,float *y,const ow *g,const ow *b){
    float m=0,v=0;for(unsigned i=0;i<OD;i++)m+=x[i];m/=OD;
    for(unsigned i=0;i<OD;i++){float z=x[i]-m;v+=z*z;}
    float inv=1/sqrtf(v/OD+1e-5f);for(unsigned i=0;i<OD;i++)y[i]=(x[i]-m)*inv*at(g,i)+at(b,i);
}
int ov_step(ov_context *c,int id,const float *rates,float *logits,int *route){
    if(!c||!logits||id<0||id>=OV||c->pos>=OT)return -1;
    if(rates)for(unsigned j=0;j<4;j++)if(!isfinite(rates[j]))return -2;
    unsigned t=c->pos,hd=OD/OH;
    for(unsigned j=0;j<OD;j++)c->x[j]=at(&w_wte,id*OD+j)+at(&w_wpe,t*OD+j);
    if(rates){mv(&w_snn_proj,rates,c->tmp,4,OD);for(unsigned j=0;j<OD;j++)c->x[j]+=c->tmp[j];}
    for(unsigned l=0;l<OL;l++){
        const olayer *w=&layers[l];
        norm(c->x,c->n,w->g1,w->b1);
        mv(w->q,c->n,c->q,OD,OD);mv(w->k,c->n,c->key[l][t],OD,OD);mv(w->v,c->n,c->val[l][t],OD,OD);
        for(unsigned h=0;h<OH;h++){
            unsigned off=h*hd;float mx=-INFINITY,sum=0;
            for(unsigned k=0;k<=t;k++){float s=0;for(unsigned j=0;j<hd;j++)s+=c->q[off+j]*c->key[l][k][off+j];c->scores[k]=s/sqrtf((float)hd);if(c->scores[k]>mx)mx=c->scores[k];}
            for(unsigned k=0;k<=t;k++){c->scores[k]=expf(c->scores[k]-mx);sum+=c->scores[k];}
            for(unsigned k=0;k<=t;k++)c->scores[k]/=sum;
            for(unsigned j=0;j<hd;j++){float s=0;for(unsigned k=0;k<=t;k++)s+=c->scores[k]*c->val[l][k][off+j];c->a[off+j]=s;}
        }
        mv(w->o,c->a,c->tmp,OD,OD);for(unsigned j=0;j<OD;j++)c->x[j]+=c->tmp[j];
        norm(c->x,c->n,w->g2,w->b2);mv(w->router,c->n,c->r,OD,OE);
        unsigned e=0;for(unsigned j=1;j<OE;j++)if(c->r[j]>c->r[e])e=j;
        if(route)route[l]=(int)e;
        mv(w->base[e],c->n,c->f,OD,OF);mv(w->ea[e],c->n,c->lo,OD,OR);
        for(unsigned j=0;j<OF;j++){float z=c->f[j]+at(w->ebias[e],j);for(unsigned i=0;i<OR;i++)z+=c->lo[i]*at(w->eb[e],i*OF+j);c->f[j]=OISV2?fmaxf(z,0):z;}
        mv(w->out,c->f,c->tmp,OF,OD);for(unsigned j=0;j<OD;j++)c->x[j]+=c->tmp[j]+at(w->bias,j);
        if(OISV2){
            for(unsigned j=0;j<OP;j++)c->p[j]=at(w->ple,id*OP+j);
            mv(w->pleproj,c->p,c->tmp,OP,OD);float gate=0;
            for(unsigned j=0;j<OD;j++)gate+=c->n[j]*at(w->plegate,j);
            gate=1/(1+expf(-fmaxf(-30,fminf(30,gate))));
            for(unsigned j=0;j<OD;j++)c->x[j]+=gate*c->tmp[j];
        }
    }
    norm(c->x,c->n,&w_gf,&w_bf);
#if defined(OV_HEAD_W4A8) && OD%32==0
    int8_t aq[OD];float scale=0;
    for(unsigned i=0;i<OD;i++){if(!isfinite(c->n[i]))return -3;scale=fmaxf(scale,fabsf(c->n[i]));}
    scale=fmaxf(scale/127,1e-12f);for(unsigned i=0;i<OD;i++)aq[i]=(int8_t)lrintf(fmaxf(-127,fminf(127,c->n[i]/scale)));
#endif
    for(unsigned j=0;j<OV;j++){
        float s=0;
#if defined(OV_HEAD_W4A8) && OD%32==0
        for(unsigned i=0;i<OD;i+=32){int32_t acc=0;unsigned k=j*OD+i;
            for(unsigned u=0;u<32;u+=2){unsigned b=w_wte.q[(k+u)>>1];acc+=aq[i+u]*((int)((b&15)^8)-8);acc+=aq[i+u+1]*((int)((b>>4)^8)-8);}
            s+=acc*scale*w_wte.s[k>>5];
        }
#else
        for(unsigned i=0;i<OD;i++)s+=c->n[i]*at(&w_wte,j*OD+i);
#endif
        logits[j]=s;
        if(!isfinite(s))return -3;
    }
    c->pos++;return 0;
}
/* Optional 4 sensor inputs -> fixed 8 LIF -> 4 rates. */
int ov_step_sensor(ov_context *c,int id,const float *sensors,float *logits,int *route){
    if(!c||!sensors||!logits||id<0||id>=OV||c->pos>=OT)return -1;
    for(unsigned i=0;i<4;i++)if(!isfinite(sensors[i])||fabsf(sensors[i])>1)return -2;
    float r[4]={0};for(unsigned i=0;i<8;i++){c->snn[i]=.9f*c->snn[i]+sensors[i/2];if(c->snn[i]>.5f){r[i/2]+=.5f;c->snn[i]=0;}}
    return ov_step(c,id,r,logits,route);
}
