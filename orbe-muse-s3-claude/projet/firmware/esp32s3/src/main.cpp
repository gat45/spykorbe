#include <Arduino.h>
#include <Preferences.h>
#include "cortex.h"

static Orb brain;
static float input[4];
static bool live;
static Preferences memory;

void setup() {
    Serial.begin(115200);
    if(memory.begin("spy-orb-v2",true)) {
        auto &w=brain.net[0].w;
        if(memory.getBytesLength("rnn")==sizeof(w)) memory.getBytes("rnn",w,sizeof(w));
        memory.end();
    }
}

static void command(char *line) {
    if(!strcmp(line,"save")) {
        auto &w=brain.net[brain.large].w;
        bool ok=memory.begin("spy-orb-v2",false);
        if(ok) {
            ok=memory.putBytes("rnn",w,sizeof(w))==sizeof(w);
            memory.end();
        }
        Serial.println(ok?"{\"saved\":true}":"{\"saved\":false}");
    } else if(!strcmp(line,"demo")) live=false;
    else {
        float a[4];
        char tail;
        if(sscanf(line,"%f %f %f %f %c",a,a+1,a+2,a+3,&tail)!=4) return;
        for(float x:a) if(!isfinite(x)||x<0||x>1) return;
        memcpy(input,a,sizeof(a));
        live=true;
    }
}

void loop() {
    static char line[80];
    static unsigned used, last;
    for(int budget=80;budget-- && Serial.available();) {
        char c=Serial.read();
        if(c=='\n') {
            if(used<sizeof(line)) { line[used]=0; command(line); }
            used=0;
        } else if(c!='\r' && used<sizeof(line)) line[used++]=c;
    }
    unsigned now=millis();
    if(now-last<100) { delay(1); return; }
    last=now;
    if(!live) for(int j=0;j<4;j++) input[j]=.5f+.45f*sinf(now*.001f*(j+1));
    unsigned start=micros();
    orb_step(&brain,input);
    unsigned elapsed=micros()-start;
    if(!Serial) return;
    auto &net=brain.net[brain.large];
    unsigned n=100+100*brain.large, hist[4]={};
    for(unsigned i=0;i<n;i++) hist[brain.cells[100*brain.large+i].precision]++;
    Serial.printf("{\"demo\":%s,\"n\":%u,\"us\":%u,\"pulse\":%u,\"bits2_4_8_16\":[%u,%u,%u,%u],\"faces\":[",
                  live?"false":"true",n,elapsed,brain.pulse,hist[0],hist[1],hist[2],hist[3]);
    for(int f=0;f<11;f++) Serial.printf("%s%.3f",f?",":"",net.rates[f]);
    Serial.println("]}");
}
