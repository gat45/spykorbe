// Orbe qui parle: ORBE V2 (memellm projects/orbe, lang-fr) writes text one token per frame.
// Pure C so the host test can include it. No heap: the caller owns the model context.
// The model sees 16 tokens; past that it restarts from the last 8. Output is French-looking
// babble, not meaning.
#pragma once
#include <math.h>
#include <stdint.h>
#include <string.h>
#include "orbe_v2_runtime.h"

enum { TALK_V=260, TALK_T=16, TALK_KEEP=8, TALK_MAX=124, TALK_COLS=22, TALK_LINES=6 };

typedef struct {
    ov_context *ctx;
    float logits[TALK_V];
    int hist[TALK_T], nhist, pos;
    uint8_t text[TALK_MAX+4];   // Latin-1 codepoints shown on screen
    int len;
    char raw[2*TALK_MAX+8];     // UTF-8 bytes, for the log
    int nraw;
    unsigned cp, need, rng;
    float temp;
    int active, tokens;
} talk_t;

// Byte pairs merged by the tokenizer, in merge order: "ai" "le" "ou" "é".
static const uint8_t talk_merge[4][2]={{97,105},{108,101},{111,117},{195,169}};

static inline int talk_encode(const char *s,int *out,int max) {
    int n=0;
    for(;*s && n<max;s++) out[n++]=(unsigned char)*s;
    for(int m=0;m<4;m++) {
        int w=0;
        for(int i=0;i<n;i++) {
            if(i+1<n && out[i]==talk_merge[m][0] && out[i+1]==talk_merge[m][1]) { out[w++]=256+m; i++; }
            else out[w++]=out[i];
        }
        n=w;
    }
    return n;
}

static inline void talk_put(talk_t *t,unsigned c) {
    if(c<32) c=' ';
    if(c==' ' && (t->len==0 || t->text[t->len-1]==' ')) return;
    if(t->len<TALK_MAX) t->text[t->len++]=(uint8_t)c;
}

// UTF-8 in, Latin-1 out. Unknown symbols are dropped, typographic quotes made plain.
static inline void talk_byte(talk_t *t,unsigned b) {
    if(t->nraw<(int)sizeof(t->raw)-1) t->raw[t->nraw++]=(char)b;
    unsigned c;
    if(b<0x80) { t->need=0; c=b; }
    else if(b>=0xC0) {
        t->need=b<0xE0?1:b<0xF0?2:3;
        t->cp=b&(b<0xE0?0x1F:b<0xF0?0x0F:0x07);
        return;
    } else {
        if(!t->need) return;
        t->cp=(t->cp<<6)|(b&0x3F);
        if(--t->need) return;
        c=t->cp;
    }
    if(c==0x2018 || c==0x2019) c='\'';
    else if(c==0x201C || c==0x201D || c==0xAB || c==0xBB) c='"';
    else if(c==0x2026) c='.';
    else if(c==0x153) { talk_put(t,'o'); c='e'; }
    else if(c==0x7F || (c>=0x80 && c<0xC0 && c!=0xB0) || c>0xFF) return;
    talk_put(t,c);
}

static inline void talk_bytes(talk_t *t,int id) {
    if(id<256) talk_byte(t,(unsigned)id);
    else { talk_byte(t,talk_merge[id-256][0]); talk_byte(t,talk_merge[id-256][1]); }
}

// Feed one token. When the 16-token window is full, restart from the last 8.
static inline int talk_push(talk_t *t,int id) {
    if(t->pos==TALK_T) {
        ov_reset(t->ctx);
        t->pos=0;
        int k=t->nhist<TALK_KEEP?t->nhist:TALK_KEEP;
        for(int i=t->nhist-k;i<t->nhist;i++) {
            if(ov_step(t->ctx,t->hist[i],NULL,t->logits,NULL)) return -1;
            t->pos++;
        }
    }
    if(ov_step(t->ctx,id,NULL,t->logits,NULL)) return -1;
    t->pos++;
    if(t->nhist==TALK_T) { memmove(t->hist,t->hist+1,(TALK_T-1)*sizeof(int)); t->nhist--; }
    t->hist[t->nhist++]=id;
    return 0;
}

static inline float talk_rand(talk_t *t) {
    t->rng=t->rng*1664525u+1013904223u;
    return (t->rng>>8)*(1.f/16777216);
}

// Temperature sampling with a min-p cut (5% of the best token). Control bytes never come out.
static inline int talk_sample(talk_t *t) {
    float *l=t->logits, mx=-INFINITY;
    for(int v=32;v<TALK_V;v++) if(v!=127 && l[v]>mx) mx=l[v];
    float sum=0;
    for(int v=0;v<TALK_V;v++) {
        float z=(l[v]-mx)/t->temp;
        l[v]=(v<32 || v==127 || z<-3.f)?0:expf(z);
        sum+=l[v];
    }
    float r=talk_rand(t)*sum;
    int last=' ';
    for(int v=32;v<TALK_V;v++) {
        if(l[v]<=0) continue;
        last=v;
        if((r-=l[v])<=0) return v;
    }
    return last;
}

static inline void talk_start(talk_t *t,const char *prompt,float temp,unsigned seed) {
    ov_context *ctx=t->ctx;
    memset(t,0,sizeof(*t));
    t->ctx=ctx;
    ov_reset(ctx);
    t->temp=temp<.3f?.3f:temp>1.5f?1.5f:temp;
    t->rng=seed|1;
    int ids[48], n=talk_encode(prompt,ids,48);
    for(int i=0;i<n;i++) {
        talk_bytes(t,ids[i]);
        if(talk_push(t,ids[i])) return;
    }
    t->active=n>0;
}

// One token. Returns 1 if a character was added. Stops after a sentence end past 40
// characters, at the length cap, or if the model fails.
static inline int talk_tick(talk_t *t) {
    if(!t->active) return 0;
    int before=t->len, id=talk_sample(t);
    talk_bytes(t,id);
    t->tokens++;
    int end=t->len>0?t->text[t->len-1]:0;
    if(talk_push(t,id) || t->len>=TALK_MAX-3 || t->tokens>=200 ||
       (t->len>=40 && (end=='.' || end=='!' || end=='?')))
        t->active=0;
    if(!t->active && t->len>=TALK_MAX-3) {
        while(t->len>0 && t->text[t->len-1]!=' ') t->len--;
        memcpy(t->text+t->len,"...",3);
        t->len+=3;
    }
    if(t->nraw<(int)sizeof(t->raw)) t->raw[t->nraw]=0;
    return t->len>before;
}

// Greedy word wrap. Fills line starts and lengths, returns the line count (at most max).
static inline int talk_wrap(const talk_t *t,int *start,int *len,int max) {
    int n=0, i=0;
    while(i<t->len && n<max) {
        while(i<t->len && t->text[i]==' ') i++;
        if(i>=t->len) break;
        int end=i+TALK_COLS<t->len?i+TALK_COLS:t->len;
        if(end<t->len && t->text[end]!=' ') {
            int k=end;
            while(k>i && t->text[k-1]!=' ') k--;
            if(k>i) end=k;
        }
        int e=end;
        while(e>i && t->text[e-1]==' ') e--;
        start[n]=i; len[n]=e-i; n++;
        i=end;
    }
    return n;
}

// Glyph for a Latin-1 codepoint. Lowercase accents sit in the two free top rows,
// the cedilla in row 7. Capitals lose their accent (no room in 7 rows).
static inline void talk_glyph(unsigned c,uint8_t g[5]) {
    // 5x7 font, columns bit 0 = top. ASCII 32..126.
    static const uint8_t talk_font[95][5]={
    {0,0,0,0,0},{0,0,0x5F,0,0},{0,7,0,7,0},{0x14,0x7F,0x14,0x7F,0x14},{0x24,0x2A,0x7F,0x2A,0x12},
    {0x23,0x13,8,0x64,0x62},{0x36,0x49,0x55,0x22,0x50},{0,5,3,0,0},{0,0x1C,0x22,0x41,0},{0,0x41,0x22,0x1C,0},
    {8,0x2A,0x1C,0x2A,8},{8,8,0x3E,8,8},{0,0x50,0x30,0,0},{8,8,8,8,8},{0,0x60,0x60,0,0},
    {0x20,0x10,8,4,2},{0x3E,0x51,0x49,0x45,0x3E},{0,0x42,0x7F,0x40,0},{0x42,0x61,0x51,0x49,0x46},{0x21,0x41,0x45,0x4B,0x31},
    {0x18,0x14,0x12,0x7F,0x10},{0x27,0x45,0x45,0x45,0x39},{0x3C,0x4A,0x49,0x49,0x30},{1,0x71,9,5,3},{0x36,0x49,0x49,0x49,0x36},
    {6,0x49,0x49,0x29,0x1E},{0,0x36,0x36,0,0},{0,0x56,0x36,0,0},{8,0x14,0x22,0x41,0},{0x14,0x14,0x14,0x14,0x14},
    {0,0x41,0x22,0x14,8},{2,1,0x51,9,6},{0x32,0x49,0x79,0x41,0x3E},{0x7E,0x11,0x11,0x11,0x7E},{0x7F,0x49,0x49,0x49,0x36},
    {0x3E,0x41,0x41,0x41,0x22},{0x7F,0x41,0x41,0x22,0x1C},{0x7F,0x49,0x49,0x49,0x41},{0x7F,9,9,1,1},{0x3E,0x41,0x41,0x51,0x32},
    {0x7F,8,8,8,0x7F},{0,0x41,0x7F,0x41,0},{0x20,0x40,0x41,0x3F,1},{0x7F,8,0x14,0x22,0x41},{0x7F,0x40,0x40,0x40,0x40},
    {0x7F,2,4,2,0x7F},{0x7F,4,8,0x10,0x7F},{0x3E,0x41,0x41,0x41,0x3E},{0x7F,9,9,9,6},{0x3E,0x41,0x51,0x21,0x5E},
    {0x7F,9,0x19,0x29,0x46},{0x46,0x49,0x49,0x49,0x31},{1,1,0x7F,1,1},{0x3F,0x40,0x40,0x40,0x3F},{0x1F,0x20,0x40,0x20,0x1F},
    {0x7F,0x20,0x18,0x20,0x7F},{0x63,0x14,8,0x14,0x63},{3,4,0x78,4,3},{0x61,0x51,0x49,0x45,0x43},{0,0x7F,0x41,0x41,0},
    {2,4,8,0x10,0x20},{0,0x41,0x41,0x7F,0},{4,2,1,2,4},{0x40,0x40,0x40,0x40,0x40},{0,1,2,4,0},
    {0x20,0x54,0x54,0x54,0x78},{0x7F,0x48,0x44,0x44,0x38},{0x38,0x44,0x44,0x44,0x20},{0x38,0x44,0x44,0x48,0x7F},{0x38,0x54,0x54,0x54,0x18},
    {8,0x7E,9,1,2},{8,0x14,0x54,0x54,0x3C},{0x7F,8,4,4,0x78},{0,0x44,0x7D,0x40,0},{0x20,0x40,0x44,0x3D,0},
    {0,0x7F,0x10,0x28,0x44},{0,0x41,0x7F,0x40,0},{0x7C,4,0x18,4,0x78},{0x7C,8,4,4,0x78},{0x38,0x44,0x44,0x44,0x38},
    {0x7C,0x14,0x14,0x14,8},{8,0x14,0x14,0x18,0x7C},{0x7C,8,4,4,8},{0x48,0x54,0x54,0x54,0x20},{4,0x3F,0x44,0x40,0x20},
    {0x3C,0x40,0x40,0x20,0x7C},{0x1C,0x20,0x40,0x20,0x1C},{0x3C,0x40,0x30,0x40,0x3C},{0x44,0x28,0x10,0x28,0x44},{0x0C,0x50,0x50,0x50,0x3C},
    {0x44,0x64,0x54,0x4C,0x44},{0,8,0x36,0x41,0},{0,0,0x7F,0,0},{0,0x41,0x36,8,0},{2,1,2,4,2}};

    static const char base[]="aaaaaaaceeeeiiiidnooooo/ouuuuypy";
    static const uint8_t acc[32]={1,2,3,5,4,0,0,6,1,2,3,4,1,2,3,4,0,5,1,2,3,5,4,0,0,1,2,3,4,2,0,4};
    static const uint8_t mark[7][5]={{0},{0,1,2,0,0},{0,0,2,1,0},{0,2,1,2,0},{0,1,0,1,0},{2,1,2,1,0},{0,0,0x80,0x80,0}};
    unsigned a=0;
    if(c==0xB0) { static const uint8_t deg[5]={0,6,9,6,0}; memcpy(g,deg,5); return; }
    if(c==0xD7) c='x';
    else if(c==0xDF) c='s';
    else if(c>=0xE0 && c<=0xFF) { a=acc[c-0xE0]; c=(unsigned char)base[c-0xE0]; }
    else if(c>=0xC0 && c<0xE0) c=(unsigned char)base[c-0xC0]-32;
    if(c<32 || c>126) c='?';
    memcpy(g,talk_font[c-32],5);
    if(a && c=='i') g[2]=0x7C;
    for(int i=0;a && i<5;i++) g[i]|=mark[a][i];
}
