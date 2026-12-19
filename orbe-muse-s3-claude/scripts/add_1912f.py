import sys
p=sys.argv[1]; s=open(p,encoding='utf-8').read()
def rep(a,b):
    global s
    assert s.count(a)==1, a[:80]; s=s.replace(a,b)
rep('NULL,4,&orb_rtask,xPortGetCoreID()^1', 'NULL,1,&orb_rtask,xPortGetCoreID()^1')   # 19/12 f: under the neuron worker (2)
rep('        vTaskDelayUntil(&start,pdMS_TO_TICKS(40));   /* at most 25 frames a second */',
    '        vTaskDelayUntil(&start,pdMS_TO_TICKS(orb_budget_ok ? 40 : 200));   /* 25 fps; lean: the 5 Hz the UI shows (19/12 f) */')
rep('''        char s[120]; int n=0; float raw=0, gated=0, lin=0, g=0;
        for(int f=0;f<11;f++) {
            float pe=fwm.perr[f]>1e-9f ? fwm.perr[f] : 1e-9f;
            float sk=1-fwm.gerr[f]/pe;
            raw+=1-fwm.err[f]/pe; gated+=sk; lin+=1-fwm.lerr[f]/pe; g+=fwm.gate[f];
            if(n<(int)sizeof(s)-8) n+=snprintf(s+n,sizeof(s)-n," %+.2f",sk);
        }
        ESP_LOGI("spykorbe","faces wm skill vs persistence (gated, per face):%s | mean gated=%+.3f raw=%+.3f linear=%+.3f gate=%.2f step=%ums",
                 s,gated/11,raw/11,lin/11,g/11,v->dt_us/1000);''',
'''        /* 19/12 f: a face that does not move has no skill to show (was +1.00); pooled over moving faces. */
        char s[120]; int n=0, moving=0; float P=0, G=0, R=0, L=0, g=0;
        for(int f=0;f<11;f++) {
            int mv=fwm.perr[f]>1e-6f;
            float sk=mv ? 1-fwm.gerr[f]/fwm.perr[f] : 0;
            if(mv) { moving++; P+=fwm.perr[f]; G+=fwm.gerr[f]; R+=fwm.err[f]; L+=fwm.lerr[f]; }
            g+=fwm.gate[f];
            if(n<(int)sizeof(s)-8) n+=snprintf(s+n,sizeof(s)-n,mv ? " %+.2f" : "   .  ",sk);
        }
        ESP_LOGI("spykorbe","faces wm skill vs persistence (gated, per face):%s | pooled %d moving: gated=%+.3f raw=%+.3f linear=%+.3f gate=%.2f step=%ums",
                 s,moving,P>0?1-G/P:0,P>0?1-R/P:0,P>0?1-L/P:0,g/11,v->dt_us/1000);''')
open(p,'w',encoding='utf-8',newline='').write(s); print('ok')
