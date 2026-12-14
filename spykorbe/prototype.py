"""Experimental host-only reservoir; no phone I/O, no OEM call, no HTP claim."""
import argparse
import json
import platform
from pathlib import Path
import time
import numpy as np
from topology import make_weights, rewire, metrics

N = 100
HORIZON = 12
WASHOUT = 32
SEEDS = (11, 23, 37, 51, 79)
VARIANTS = ('lif_fast', 'lif_mid', 'lif_slow', 'lif_multi_tau', 'alif', 'mixed', 'mixed_no_cross', 'mixed_no_recurrence', 'mn', 'rf', 'lif_matched_tau', 'mixed_within', 'mixed_ring', 'mixed_small_world', 'mixed_modular')
# Fixed before the benchmark; no parameters chosen from test errors.
# Types 0=LIF, 1=ALIF, 2=MN-inspired, 3=linear resonator+threshold.
# This is a reduced MN-inspired model, not the canonical paper equations.



class Cortex:
    def __init__(self, variant, seed=11):
        if variant not in VARIANTS:
            raise ValueError('unknown variant')
        self.variant = variant
        self.W, self.B, self.sign = make_weights(seed)
        self.kind = np.arange(N) % 4 if variant.startswith('mixed') else np.zeros(N, dtype=int)
        if variant in ('alif','mn','rf'):
            self.kind.fill({'alif':1,'mn':2,'rf':3}[variant])
        self.decay = np.full(N, {'lif_fast': .6, 'lif_slow': .96}.get(variant, .82))
        if variant == 'lif_multi_tau':
            self.decay = np.resize([.6, .82, .91, .96], N)
        if variant.startswith('mixed') or variant == 'lif_matched_tau':
            self.decay = np.resize([.6,.91,.82,.82],N)
        topologies = {'mixed_within':'within', 'mixed_ring':'ring',
                      'mixed_small_world':'small_world', 'mixed_modular':'modular'}
        if variant in topologies:
            self.W = rewire(self.W, seed+100000, topologies[variant], self.kind)
        if variant == 'mixed_no_cross':
            self.W *= self.kind[:, None] == self.kind[None, :]
        if variant == 'mixed_no_recurrence':
            self.W.fill(0)
        self.reset()

    def reset(self):
        self.v = np.zeros(N)
        self.a = np.zeros(N)   # adaptive threshold (ALIF)
        self.x = np.zeros(N)   # slow current (MN) / quadrature state (RF)
        self.y = np.zeros(N)   # second current (MN) / unused (RF)
        self.r = np.zeros(N, dtype=np.int64)
        self.s = np.zeros(N)
        self.trace = np.zeros(N)

    def step(self, u):
        u = np.asarray(u, dtype=np.float64)
        if u.shape != (4,) or not np.isfinite(u).all() or np.max(np.abs(u)) > 2:
            raise ValueError('invalid bounded input')
        old = self.s.copy()
        I = self.W @ old + self.B @ u
        v = self.decay * self.v + I
        a = .95 * self.a
        x = self.x.copy(); y = self.y.copy()
        mn = self.kind == 2; rf = self.kind == 3; al = self.kind == 1
        # Linear decaying post-spike currents, one positive and one negative.
        x[mn] = .72*self.x[mn] + .24*old[mn]
        y[mn] = .96*self.y[mn] - .07*old[mn]
        v[mn] += x[mn] + y[mn]
        # Damped planar oscillator; simultaneous update using previous state.
        c, s = .91*np.cos(.42), .91*np.sin(.42)
        v[rf] = c*self.v[rf] - s*self.x[rf] + I[rf]
        x[rf] = s*self.v[rf] + c*self.x[rf]
        threshold = 1. + a*al
        spike = (self.r == 0) & (v >= threshold)
        # A refractory neuron remains at reset for two full following steps.
        blocked = self.r > 0
        self.v = np.where(spike | blocked, 0., np.clip(v, -8., 8.))
        self.a = a + .2*spike*al
        self.x = np.clip(x, -8., 8.)
        self.y = np.clip(y, -8., 8.)
        self.r = np.where(spike, 2, np.maximum(self.r-1, 0))
        self.s = spike.astype(np.float64)
        self.trace = .9*self.trace + self.s
        return self.s.copy()

    def encode(self, obs):
        self.reset()
        z = []
        for u in obs:
            self.step(u)
            z.append(self.trace.copy())  # Only causal spike traces, no hidden state leakage.
        return np.array(z)


def thermal_step(T, heat, action, ambient, cooling):
    # Synthetic nondimensional two-state plant. Not a calibrated phone model.
    heat = .94*heat + .06*(action**1.5)
    T = T + .025*heat - cooling*(T-ambient)
    return T, heat


def episode(seed, ood=False, length=320):
    rng = np.random.default_rng(seed)
    T, heat = .32, 0.0
    ambient = .22 if not ood else .32
    cooling = .045 if not ood else .026
    u, y = [], []
    a = .1
    for t in range(length):
        if t % (11 if ood else 19) == 0:
            a = float(rng.uniform(.05, 1.0))
        pressure = float(np.clip(.4*a + rng.normal(0,.1),0,1))
        # Observations: temperature, current requested load, memory pressure, ambient.
        u.append([T, a, pressure, ambient])
        # Counterfactual forecast label: hold current action and ambient for H steps.
        # The latent heat state is known ONLY to the synthetic plant, never to the readout.
        p, h = T, heat
        for _ in range(HORIZON):
            p, h = thermal_step(p,h,a,ambient,cooling)
        y.append(p-T)
        T, heat = thermal_step(T,heat,a,ambient,cooling)
    return np.array(u), np.array(y)


def features(obs, variant, seed):
    if variant == 'linear':
        return obs
    if variant == 'lagged_linear':
        return np.concatenate([obs]+[np.concatenate([np.repeat(obs[:1],k,axis=0),obs[:-k]],axis=0) for k in (1,2,4,8,16,32)],axis=1)
    return np.concatenate([obs,Cortex(variant,seed).encode(obs)],axis=1)


def get_data(variant, seed, episode_ids, ood=False):
    X,Y=[],[]
    for s in episode_ids:
        u,y=episode(s,ood)
        X.append(features(u,variant,seed)[WASHOUT:]);Y.append(y[WASHOUT:])
    return np.concatenate(X),np.concatenate(Y)


def fit(X,y,reg):
    mean=X.mean(0); std=np.maximum(X.std(0),1e-8)
    Z=(X-mean)/std
    w=np.linalg.solve(Z.T@Z+reg*np.eye(Z.shape[1]),Z.T@(y-y.mean()))
    return mean,std,w,y.mean()


def pred(X,fit):
    mean,std,w,b=fit
    return ((X-mean)/std)@w+b


def self_tests():
    checks=0
    def check(v,msg):
        nonlocal checks
        if not v: raise AssertionError(msg)
        checks+=1
    for kind in VARIANTS:
        c=Cortex(kind)
        check(np.all(np.diag(c.W)==0),'no self loops')
        check(np.all(c.W*c.sign[None,:]>=0),'Dale')
        check(np.count_nonzero(c.W)<=500,'sparse mask')
        check(np.all(c.encode(np.zeros((40,4)))==0),'silence')
        c.reset()
        for _ in range(60):
            prev=c.r.copy(); s=c.step(np.ones(4))
            check(not np.any(s[prev>0]),'refractory')
            check(np.isfinite(c.v).all() and np.isfinite(c.x).all(),'finite')
        u,_=episode(123)
        a=c.encode(u); b=c.encode(u)
        check(np.array_equal(a,b),'repeatability')
        c.reset(); rows=[]
        for chunk in np.array_split(u,7):
            for i in chunk:
                c.step(i); rows.append(c.trace.copy())
        check(np.array_equal(a,np.array(rows)),'chunk parity')
        for bad in ([float('nan'),0,0,0],[3,0,0,0],[0]):
            try: c.step(bad)
            except ValueError: check(True,'invalid input refused')
            else: check(False,'invalid input accepted')
    c=Cortex('mixed');c.W.fill(0);c.B.fill(0)
    c.W[1,0]=0 # neuron 0 is inhibitory; choose excitatory source 4? 4 excitatory, LIF
    c.W[1,4]=.3 # cross-type synapse from LIF 4 to ALIF 1
    c.v[1]=.9; c.s[4]=1
    c.step(np.zeros(4)); check(c.s[1]==1,'cross-type causal positive control')
    c.reset(); c.v[1]=.9; c.step(np.zeros(4)); check(c.s[1]==0,'cross-type negative control')
    # Spike is an event on exact equality, including adaptive threshold.
    c=Cortex('alif');c.W.fill(0);c.B.fill(0);c.B[0,0]=1
    c.step([1,0,0,0]); check(c.s[0]==1,'threshold equality')
    c=Cortex('mixed'); check(np.bincount(c.kind).tolist()==[25,25,25,25],'balanced types')
    c=Cortex('mixed_within'); d=Cortex('mixed')
    check(np.count_nonzero(c.W)==np.count_nonzero(d.W)==500,'matched edge count')
    check(np.array_equal(np.sort(c.W,axis=0),np.sort(d.W,axis=0)),'matched column weights')
    check(not np.any(c.W[c.kind[:,None]!=c.kind[None,:]]),'within type only')
    check(np.array_equal(Cortex('lif_matched_tau').decay,d.decay),'matched time constants')
    # Topological controls: identical weight magnitudes, outdegree and signs.
    for seed in SEEDS:
        d=Cortex('mixed',seed); groups=d.kind
        for variant in ('mixed_within','mixed_ring','mixed_small_world','mixed_modular'):
            c=Cortex(variant,seed)
            check(np.array_equal(np.sort(c.W,axis=0),np.sort(d.W,axis=0)),'exact column weights')
            check(np.array_equal(np.count_nonzero(c.W,axis=0),np.full(N,5)),'exact degree')
            check(np.array_equal(c.W,Cortex(variant,seed).W),'deterministic topology')
            m=metrics(c.W,groups)
            check(m['edges']==500 and m['density']==500/(100*99),'density excluding diagonal')
            check(0<=m['reachable_fraction']<=1,'reachability bounds')
            if variant=='mixed_within': check(m['cross_edges']==0 and m['reachable_fraction']<=24/99,'disconnected modules')
            if variant=='mixed_modular': check(m['cross_edges']==100,'exact cross budget')
        check(np.array_equal(rewire(d.W,seed,'ring'),rewire(d.W,seed,'small_world',p=0)),'p=0 ring equality')
    chain=np.zeros((3,3));chain[1,0]=1;chain[2,1]=1
    m=metrics(chain)
    check(m['reachable_fraction']==.5 and m['mean_reachable_path']==4/3,'directed path oracle')
    for kwargs in ({'mode':'small_world','p':-1},{'mode':'within','groups':np.arange(N)}, {'mode':'modular','groups':d.kind,'cross':6}):
        try: rewire(d.W,11,**kwargs)
        except ValueError: check(True,'invalid topology refused')
        else: check(False,'invalid topology accepted')
    return checks


def run():
    check_count=self_tests()
    records=[]; start=time.perf_counter()
    variants=('persistence','linear','lagged_linear')+VARIANTS
    train_ids=range(100,106); val_ids=range(200,202); test_ids=range(300,303); ood_ids=range(400,403)
    for seed in SEEDS:
        for v in variants:
            begin=time.perf_counter()
            if v=='persistence':
                vals=[]
                for ids,ood in ((test_ids,False),(ood_ids,True)):
                    y=np.concatenate([episode(i,ood)[1][WASHOUT:] for i in ids]); vals.append(float(np.abs(y).mean()))
                reg=None
            else:
                X,Y=get_data(v,seed,train_ids); V,W=get_data(v,seed,val_ids)
                opts=[(.1,fit(X,Y,.1)),(1.,fit(X,Y,1.)),(10.,fit(X,Y,10.))]
                reg,m=min(opts,key=lambda kv: np.abs(pred(V,kv[1])-W).mean())
                vals=[]
                for ids,ood in ((test_ids,False),(ood_ids,True)):
                    x,y=get_data(v,seed,ids,ood);vals.append(float(np.abs(pred(x,m)-y).mean()))
            records.append(dict(seed=seed,variant=v,mae_id=vals[0],mae_ood=vals[1],ridge=reg,host_seconds=time.perf_counter()-begin))
    summary={v:{k:float(np.mean([r[k] for r in records if r['variant']==v])) for k in ('mae_id','mae_ood')} for v in variants}
    for v in variants:
        for k in ('mae_id','mae_ood'):
            summary[v][k+'_sd_seed']=float(np.std([r[k] for r in records if r['variant']==v],ddof=1))
    result=dict(environment={'platform':platform.platform(),'numpy':np.__version__,'python':platform.python_version()},neurons=N,steps_per_forecast=HORIZON,tests=check_count,seeds=SEEDS,episodes={'train':list(train_ids),'validation':list(val_ids),'test':list(test_ids),'ood':list(ood_ids),'length':320,'washout':WASHOUT},summary=summary,topology={v:metrics(Cortex(v,SEEDS[0]).W,Cortex(v,SEEDS[0]).kind) for v in ('mixed','mixed_within','mixed_ring','mixed_small_world','mixed_modular')},runs=records,wall_host_seconds=time.perf_counter()-start,scope='synthetic plant, frozen random reservoir and trained ridge readout only; no HTP, no real thermal control')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--test',action='store_true');p.add_argument('--output',default='results.json');args=p.parse_args()
    if args.test: print('PASS',self_tests(),'checks')
    else:
        r=run();Path(args.output).write_text(json.dumps(r,indent=2)+'\n');print('PASS',r['tests'],'checks');print(json.dumps(r['summary'],indent=2));print('Host wall seconds',r['wall_host_seconds'])
