#include "orbe_session.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
static of_context c,ref;static float z[OF_V],r[OF_V];static orbe_session s;
typedef struct {uint64_t t;unsigned calls,stop;} fake_time;
static uint64_t now(void *x){return ((fake_time*)x)->t++;}
static bool cancel(void *x){fake_time *f=x;return ++f->calls==f->stop;}
static void begin(fake_time *f,unsigned mode,const float *snap,const orbe_ngram_view *v){
    assert(orbe_session_begin(&s,&c,z,v,mode,snap,f->t,10000,f->t+10000,now,cancel,f)==0);
}
int main(void){
#ifdef ORBE_TEST_RELEASE_TABLE
    extern const uint8_t orbe_release_ngram[131072];
    orbe_ngram_view release;
    assert(orbe_ngram_bind(&release,orbe_release_ngram,131072)==0&&release.count==16384);
#endif
    fake_time f={.t=1};uint16_t next=65535;float snap[18]={0};snap[17]=1;
    const uint8_t bytes[]={1,0,0,64,5,0,255,9};orbe_ngram_view mem;
    assert(orbe_ngram_bind(&mem,bytes,sizeof(bytes))==0);
    begin(&f,ORBE_TEXT,NULL,&mem);
    assert(orbe_session_step(&s,1,&next)==0&&next==5);
    orbe_session_end(&s);begin(&f,ORBE_TOOL,NULL,&mem);
    assert(of_step(&ref,1,NULL,r,NULL)==0);
    uint16_t base;assert(orbe_ngram_predict(NULL,NULL,0,r,OF_V,0,0,r,&base)==0);
    assert(orbe_session_step(&s,1,&next)==0&&next==base&&!memcmp(z,r,sizeof(z)));
    orbe_session_end(&s);begin(&f,ORBE_TEXT,NULL,NULL);
    for(unsigned j=0;j<ORBE_MAX_TOKENS;j++){
        assert(orbe_session_step(&s,(int)(j%OF_V),&next)==0);
        if(j==OF_T){
            of_reset(&ref);
            for(unsigned k=OF_T-ORBE_REPLAY;k<=OF_T;k++)assert(of_step(&ref,(int)k,NULL,r,NULL)==0);
            assert(orbe_ngram_predict(NULL,NULL,0,r,OF_V,0,0,r,&base)==0);
            assert(next==base&&!memcmp(z,r,sizeof(z)));
        }
    }
    printf("tokens=%u replayed=%u context=%zu session=%zu\n",s.used,s.replayed,sizeof(c),sizeof(s));
    assert(s.replayed==32&&s.used==128);
    next=65535;assert(orbe_session_step(&s,0,&next)==ORBE_LIMIT&&!s.active&&next==65535);
    begin(&f,ORBE_SENSOR,snap,&mem);f.t=s.deadline;assert(orbe_session_step(&s,0,&next)==ORBE_EXPIRED&&!s.active);
    begin(&f,ORBE_SENSOR,snap,&mem);
    f.t=s.sensor_stamp+s.sensor_max_age+1;assert(orbe_session_step(&s,0,&next)==ORBE_EXPIRED&&!s.active);
    begin(&f,ORBE_TEXT,NULL,NULL);f.t=s.last_now-1;assert(orbe_session_step(&s,0,&next)==ORBE_EXPIRED&&!s.active);
    begin(&f,ORBE_TEXT,NULL,NULL);
    for(unsigned j=0;j<OF_T;j++)assert(orbe_session_step(&s,1,&next)==0);
    f.stop=f.calls+5;next=65535;
    assert(orbe_session_step(&s,1,&next)==ORBE_CANCELLED&&!s.active&&next==65535);
    f.stop=0;begin(&f,ORBE_TEXT,NULL,NULL);
    assert(orbe_session_step(&s,-1,&next)==ORBE_INVALID&&!s.active);
    snap[0]=NAN;assert(orbe_session_begin(&s,&c,z,NULL,ORBE_SENSOR,snap,f.t,100,f.t+100,now,cancel,&f)==ORBE_INVALID);
    puts("PASS session reset/replay, mode isolation, deadline, cancel, bounds, invalid state");
}
