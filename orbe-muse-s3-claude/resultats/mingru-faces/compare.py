"""Faces world model: the device's NLMS (exact replica of s3_18.py faces_step) against a frozen minGRU
(random, fixed weights) whose state feeds the same per-face NLMS head. Data: the Orbe's SNN run on the host
(dump_rates.c, bench.c inputs, reserved seeds 18341-18343). Metric: skill on the next change of each face's rate,
1 - MSE/MSE(persistence), pooled over moving faces, first 64 steps skipped. Online, no lookahead."""
import sys, numpy as np
NB=[0x02e,0x05d,0x0b3,0x163,0x2c6,0x58d,0x31a,0x634,0x668,0x5d0,0x3a0]
M=np.array([[(NB[f]>>g)&1 for g in range(11)] for f in range(11)],float); M/=M.sum(1,keepdims=True)
sig=lambda v:1/(1+np.exp(-v))

def run(R, dh=0, seed=0, recur=True, mu=.2):
    T=len(R); rng=np.random.default_rng(seed)
    nf=4+dh
    if dh:
        Wz=rng.normal(0,1/np.sqrt(22),(dh,22)); bz=rng.normal(0,.5,dh)
        Wh=rng.normal(0,1/np.sqrt(22),(dh,22)); bh=rng.normal(0,.1,dh)
    w=np.zeros((11,nf)); h=np.zeros(dh); r0=np.zeros(11); d0=np.zeros(11)
    xprev=None; perr=np.zeros(11); err=np.zeros(11); gate=np.zeros(11); pprev=np.zeros(11)
    se_raw=se_gate=se_per=0.; mov=np.zeros(11); seen=0
    acc=[]
    for t in range(T):
        r=R[t]; d=r-r0 if seen else np.zeros(11)
        if seen:
            nx=1e-3+(xprev**2).sum(1)
            e=d-pprev
            eg=d-gate*pprev
            if t>=64:
                acc.append((e**2, eg**2, d**2))
            w+=mu*(e/nx)[:,None]*xprev
            err+=.05*(e*e-err); perr+=.05*(d*d-perr)
            sk=np.where((seen>=32)&(perr>1e-9),1-err/np.maximum(perr,1e-12),0); gate=np.clip(sk,0,1)
        base=np.stack([np.full(11,.1), d, M@r-r, r],1)
        if dh:
            xin=np.r_[r,d]
            z=sig(Wz@xin+bz); ht=Wh@xin+bh
            h=(1-z)*h+z*ht if recur else ht
            x=np.c_[base, np.tile(np.clip(h,-3,3),(11,1))]
        else: x=base
        pprev=(w*x).sum(1); xprev=x; r0=r; seen+=1
    A=np.array(acc)  # steps x 3 x 11
    moving=A[:,2,:].sum(0)>1e-6*len(A)
    P=A[:,2,moving].sum(); 
    return 1-A[:,0,moving].sum()/P, 1-A[:,1,moving].sum()/P, int(moving.sum())

import csv, collections
seqs=collections.defaultdict(list)
for row in csv.reader(open(sys.argv[1])):
    seqs[(row[0],int(row[1]))].append([float(v) for v in row[3:]])
cfg=[('NLMS appareil (actuel)',0,True),('minGRU fige 16 + NLMS',16,True),('minGRU fige 32 + NLMS',32,True),
     ('controle: 16 traits aleatoires sans recurrence',16,False)]
tasks=['muse_proxy','smooth','switch','repeat','noise']
print('tache        | '+' | '.join(c[0] for c in cfg)+'   (skill brut / avec porte de confiance, moyenne 3 graines x 3 tirages)')
for task in tasks:
    out=[]
    for name,dh,rec in cfg:
        vals=[run(np.array(seqs[(task,s)]),dh,seed=k,recur=rec) for s in range(3) for k in (range(3) if dh else [0])]
        raw=np.mean([v[0] for v in vals]); gt=np.mean([v[1] for v in vals]); mv=np.mean([v[2] for v in vals])
        out.append(f'{raw:+.3f} / {gt:+.3f}')
    print(f'{task:12s} | '+' | '.join(out)+f'   ({mv:.0f} faces mobiles)')
