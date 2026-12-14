"""Frozen v0.4 protocol: synthetic cognition, no device or cognitive-gain claim."""
import argparse
import json
import platform
import time
from pathlib import Path
import numpy as np
from ..core import Cortex, VARIANTS

TASKS = ('delay','rhythm','rupture','thermal')
SEEDS = (101,173,257)
SPLITS = {'train':(1101,1102,1103,1104),'val':(1201,1202),'test':(1301,1302,1303),'ood':(1401,1402,1403)}
LENGTH, WASHOUT = 192, 32
CLASSICAL = ('persistence','linear','history','ssm')
REGS = (.1,1.,10.)


def episode(task, seed, ood=False):
    rng = np.random.default_rng(seed)
    t = np.arange(LENGTH+12)
    u = rng.uniform(-1,1,(LENGTH+12,4))*.5
    if task == 'delay':
        u[:,0] = rng.choice([-1.,1.],len(t)) if not ood else rng.uniform(-1,1,len(t))
        y = np.column_stack([np.roll(u[:,0],h) for h in (8,24)])
        naive = np.repeat(u[:,0,None],2,axis=1)
    elif task == 'rhythm':
        period = rng.uniform(19,31) if not ood else rng.uniform(11,17)
        signal = np.sin(2*np.pi*t/period+rng.uniform(0,2*np.pi))
        u[:,0] = signal + rng.normal(0,.05 if not ood else .12,len(t))
        y = np.column_stack([np.roll(signal,-h) for h in (1,4,12)])
        naive = np.repeat(u[:,0,None],3,axis=1)
    elif task == 'rupture':
        changes = np.zeros(len(t)); level = 0.
        for i in range(len(t)):
            if i % (27 if not ood else 17) == 0:
                level = (-1 if level > 0 else 1)*rng.uniform(.5,.8)
                changes[i] = 1.
            u[i,0] = level+rng.normal(0,.1 if not ood else .22)
        y = np.maximum.reduce([np.roll(changes,k) for k in range(4)])[:,None]
        naive = np.zeros_like(y)
    elif task == 'thermal':
        T,heat,a = .32,0.,.1
        ambient,cooling = (.32,.026) if ood else (.22,.045)
        ys=[]
        for i in range(len(t)):
            if i % (11 if ood else 19) == 0:
                a = float(rng.uniform(.05,1.))
            u[i] = [T,a,np.clip(.4*a+rng.normal(0,.1),0,1),ambient]
            p,h = T,heat; targets=[]
            for k in range(1,13):
                h = .94*h+.06*a**1.5; p = p+.025*h-cooling*(p-ambient)
                if k in (1,4,12): targets.append(p-T)
            ys.append(targets)
            heat = .94*heat+.06*a**1.5; T = T+.025*heat-cooling*(T-ambient)
        y = np.asarray(ys); naive = np.zeros_like(y)
    else:
        raise ValueError('unknown task')
    return u[:LENGTH],y[:LENGTH],naive[:LENGTH]


def features(u, variant, seed):
    start=time.perf_counter_ns(); spikes=None
    if variant == 'linear':
        z=u
    elif variant == 'history':
        z=np.concatenate([u]+[np.concatenate([np.repeat(u[:1],k,0),u[:-k]]) for k in range(1,33)],axis=1)
    elif variant == 'ssm':
        decay=np.geomspace(.04,.995,25)[:,None]; state=np.zeros((25,4)); rows=[]
        for v in u:
            state=decay*state+(1-decay)*v; rows.append(state.ravel().copy())
        z=np.concatenate([u,np.asarray(rows)],axis=1)
    else:
        c=Cortex(variant,seed); rows=[]; count=0
        for v in u:
            count+=int(c.step(v).sum()); rows.append(c.state.trace.copy())
        z=np.concatenate([u,np.asarray(rows)],axis=1); spikes=count/(len(u)*c.n)
    return z,(time.perf_counter_ns()-start)/len(u)/1000,spikes


def fit(X,Y,reg):
    mu=X.mean(0); sd=np.maximum(X.std(0),1e-8); Z=(X-mu)/sd; b=Y.mean(0)
    w=np.linalg.solve(Z.T@Z+reg*np.eye(Z.shape[1]),Z.T@(Y-b))
    return mu,sd,w,b


def predict(X,m):
    mu,sd,w,b=m; return ((X-mu)/sd)@w+b


def run():
    start=time.perf_counter(); records=[]
    for task in TASKS:
        data={split:[episode(task,s,split=='ood') for s in ids] for split,ids in SPLITS.items()}
        for variant in CLASSICAL+VARIANTS:
            for seed in ((None,) if variant in CLASSICAL else SEEDS):
                latency=[]; rates=[]; reg=None; size=0; parameters=0
                if variant=='persistence':
                    pred={split:[p[WASHOUT:] for _,_,p in data[split]] for split in ('test','ood')}
                else:
                    pairs={}
                    for split,episodes in data.items():
                        pairs[split]=[]
                        for u,y,_ in episodes:
                            z,us,rate=features(u,variant,seed); pairs[split].append((z[WASHOUT:],y[WASHOUT:]))
                            if split in ('test','ood'):
                                latency.append(us)
                                if rate is not None: rates.append(rate)
                    X,Y=(np.concatenate([p[i] for p in pairs['train']]) for i in (0,1))
                    V,W=(np.concatenate([p[i] for p in pairs['val']]) for i in (0,1))
                    reg,m=min(((r,fit(X,Y,r)) for r in REGS),key=lambda rm:np.abs(predict(V,rm[1])-W).mean())
                    size=X.shape[1]; parameters=size*Y.shape[1]+Y.shape[1]
                    pred={split:[predict(z,m) for z,_ in pairs[split]] for split in ('test','ood')}
                errors={split:[np.abs(p-y[WASHOUT:]).mean(0).tolist() for p,(_,y,_) in zip(pred[split],data[split])] for split in ('test','ood')}
                records.append({'task':task,'variant':variant,'seed':seed,'ridge':reg,'features':size,'readout_parameters':parameters,
                                'episode_mae':errors,'mae_id':float(np.mean(errors['test'])),'mae_ood':float(np.mean(errors['ood'])),
                                'episode_mean_us_p95':float(np.percentile(latency,95)) if latency else None,
                                'mean_spike_fraction':float(np.mean(rates)) if rates else None})
    return {'protocol':{'tasks':TASKS,'seeds':SEEDS,'splits':SPLITS,'length':LENGTH,'washout':WASHOUT,'ridge_grid':REGS,'neurons':100},
            'environment':{'platform':platform.platform(),'numpy':np.__version__,'python':platform.python_version()},
            'records':records,'wall_seconds':time.perf_counter()-start}


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',default='v04-results.json'); a=p.parse_args()
    r=run(); Path(a.output).write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    for task in TASKS:
        print(task)
        for v in CLASSICAL+('lif_multi_tau','alif','mn','rf','mixed','mixed_within','mixed_no_recurrence'):
            rows=[x for x in r['records'] if x['task']==task and x['variant']==v]
            print(v,*(f'{np.mean([x[k] for x in rows]):.6f}' for k in ('mae_id','mae_ood')))
    print('evaluations',len(r['records']),'wall_seconds',round(r['wall_seconds'],3))
