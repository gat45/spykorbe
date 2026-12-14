"""P7.2: observation-conditioned body forecasts; offline only, no device actions."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from ..body.telemetry import CHANNELS, UNITS, encode
from ..core import Cortex

HORIZONS = (1, 5, 15)
HISTORY = 8
SEEDS = (11, 23, 37)
REGS = (.001, .01, .1, 1.)
SPLITS = ('train', 'validation', 'test')


def segments(records, cadence, tolerance, scale):
    if type(cadence) is not int or cadence <= 0 or type(tolerance) is not int or not 0 <= tolerance < cadence:
        raise ValueError('invalid cadence')
    if not records:
        raise ValueError('empty session')
    device = records[0].get('device'); last = None; run = []; out = []
    if not isinstance(device,str) or not device.strip():
        raise ValueError('missing device')
    for r in records:
        t = r.get('observed_ms')
        if r.get('schema') != 1 or r.get('kind') != 'measurement' or r.get('source') != 'hexora:thermal_gate/v3' or r.get('units') != UNITS:
            raise ValueError('incompatible observation')
        if r.get('device') != device or type(t) is not int or t < 0 or (last is not None and t <= last):
            raise ValueError('device or time discontinuity')
        gap = last is not None and abs(t-last-cadence) > tolerance
        last = t
        try:
            u = encode(r,t,cadence,scale)
        except ValueError:
            u = None
        if gap or u is None:
            if run: out.append(run)
            run = []
        if u is not None: run.append((t,u))
    if run: out.append(run)
    return out


def features(u, variant, seed=11):
    u = np.asarray(u,dtype=float)
    if len(u) == 0: return np.empty((0,0))
    history = np.concatenate([u[np.maximum(np.arange(len(u))-k,0)] for k in range(HISTORY)],axis=1)
    if variant == 'history': return history
    if variant not in ('snn','history_snn'): raise ValueError('unknown variant')
    traces = Cortex('mixed',seed=seed).encode(u)
    return np.concatenate([u if variant == 'snn' else history,traces],axis=1)


def design(runs, variant, seed, cadence, tolerance):
    X=[]; Y=[]; P=[]
    for run in runs:
        t=np.asarray([r[0] for r in run],dtype=np.int64)
        u=np.asarray([r[1] for r in run]); f=features(u,variant,seed)
        for i in range(HISTORY-1,len(u)-max(HORIZONS)):
            if any(abs(int(t[i+h]-t[i])-h*cadence)>tolerance for h in HORIZONS): continue
            X.append(f[i]); P.append(np.tile(u[i],(len(HORIZONS),1)))
            Y.append(u[i+np.asarray(HORIZONS)])
    if not X: raise ValueError('no eligible forecast windows')
    return np.asarray(X),np.asarray(Y),np.asarray(P)


def fit(X,Y,reg):
    # Inputs already have fixed physical scales. Never divide by train std near zero.
    m=X.mean(0); b=Y.reshape(len(Y),-1).mean(0); z=X-m
    w=np.linalg.solve(z.T@z+reg*np.eye(z.shape[1]),z.T@(Y.reshape(len(Y),-1)-b))
    return m,w,b


def predict(X,model):
    m,w,b=model
    return ((X-m)@w+b).reshape(-1,len(HORIZONS),len(CHANNELS))


def metrics(pred,y,scale):
    e=np.abs(pred-y); physical=e*np.asarray([100.,100.,100.,scale])
    return {'mae_normalized':float(e.mean()),'mae_by_horizon_channel':physical.mean(0).tolist()}


def evaluate(sessions,cadence,tolerance,scale,declared_kind):
    if declared_kind not in ('synthetic','observed_unverified') or set(sessions)!=set(SPLITS):
        raise ValueError('dataset kind or splits')
    if type(scale) not in (int,float) or not np.isfinite(scale) or scale<=0: raise ValueError('memory scale')
    prepared={}; counts={}; device=None; previous_end=-1
    for split in SPLITS:
        runs=[]; per=[]
        if not sessions[split]: raise ValueError('empty split')
        for records in sessions[split]:
            chunks=segments(records,cadence,tolerance,scale)
            d=records[0]['device']; start=records[0]['observed_ms']; end=records[-1]['observed_ms']
            if (device is not None and d!=device) or start<=previous_end:
                raise ValueError('sessions must be disjoint chronological, same device')
            device=d; previous_end=end; runs.extend(chunks)
            per.append({'samples':len(records),'valid':sum(map(len,chunks)),'segments':len(chunks)})
        prepared[split]=runs; counts[split]=per
    results=[]; models=[]
    for variant in ('history','snn','history_snn'):
        for seed in ((11,) if variant=='history' else SEEDS):
            d={s:design(prepared[s],variant,seed,cadence,tolerance) for s in SPLITS}
            if not results:
                _,y,p=d['test']; _,vy,vp=d['validation']
                results.append({'variant':'persistence','seed':None,'windows':len(y),'validation_mae':float(np.abs(vp-vy).mean()),**metrics(p,y,scale)})
            X,Y,_=d['train']; V,T,_=d['validation']; Z,U,_=d['test']
            reg,model=min(((r,fit(X,Y,r)) for r in REGS),key=lambda rm:np.abs(predict(V,rm[1])-T).mean())
            results.append({'variant':variant,'seed':seed,'ridge':reg,'features':X.shape[1],'parameters':X.shape[1]*12+12,
                            'windows':len(U),'validation_mae':float(np.abs(predict(V,model)-T).mean()),**metrics(predict(Z,model),U,scale)})
            models.append({'variant':variant,'seed':seed,'ridge':reg,'arrays':[a.tolist() for a in model]})
    selected=min(results,key=lambda r:r['validation_mae'])
    return {'schema':1,'kind':declared_kind,'device':device,'selected':{'variant':selected['variant'],'seed':selected['seed']},'actions':False,'conditioned_on_actions':False,'cadence_ms':cadence,
            'tolerance_ms':tolerance,'memory_scale_mib':scale,'channels':CHANNELS,'units':['degC']*3+['MiB'],
            'horizons_steps':HORIZONS,'history_steps':HISTORY,'counts':counts,'results':results,'models':models}


def forecast_last(result, records, as_of_ms, ttl_ms):
    """Use validation-selected model on an observed prefix; reject stale/incomplete input."""
    if result.get('schema')!=1 or result.get('kind') not in ('synthetic','observed_unverified') or tuple(result.get('horizons_steps',()))!=HORIZONS or tuple(result.get('channels',()))!=CHANNELS or result.get('history_steps')!=HISTORY:
        raise ValueError('model contract')
    if not records or records[0].get('device')!=result.get('device'):
        raise ValueError('model device mismatch')
    cadence=result['cadence_ms']; tolerance=result['tolerance_ms']; scale=result['memory_scale_mib']
    if type(as_of_ms) is not int or type(ttl_ms) is not int or ttl_ms<=0:
        raise ValueError('invalid freshness contract')
    last=records[-1]['observed_ms']
    encode(records[-1],as_of_ms,ttl_ms,scale)
    runs=segments(records,cadence,tolerance,scale)
    if not runs or runs[-1][-1][0]!=last or len(runs[-1])<HISTORY:
        raise ValueError('insufficient continuous history')
    u=np.asarray([r[1] for r in runs[-1]]); chosen=result['selected']; variant=chosen['variant']
    if variant=='persistence': pred=np.tile(u[-1],(len(HORIZONS),1))
    else:
        f=features(u,variant,chosen['seed'])[-1:]; matches=[m for m in result['models'] if m['variant']==variant and m['seed']==chosen['seed']]
        if len(matches)!=1: raise ValueError('missing selected model')
        m,w,b=(np.asarray(a,dtype=float) for a in matches[0]['arrays'])
        if (m.shape,w.shape,b.shape)!=((f.shape[1],),(f.shape[1],12),(12,)) or not all(np.isfinite(a).all() for a in (m,w,b)):
            raise ValueError('invalid model arrays')
        pred=predict(f,(m,w,b))[0]
    if not np.isfinite(pred).all(): raise ValueError('nonfinite forecast')
    physical=pred*np.asarray([100.,100.,100.,scale])
    return {'kind':result['kind'],'device':result['device'],'actions':False,'observed_ms':last,'selected':chosen,'channels':CHANNELS,'units':['degC']*3+['MiB'],
            'forecasts':[{'target_ms':last+h*cadence,'values':row.tolist(),'within_input_contract':bool(np.all((row[:3]>0)&(row[:3]<120)) and 0<=row[3]<=2*scale)} for h,row in zip(HORIZONS,physical)]}


def demo():
    """Independent synthetic episodes; not calibrated to a phone."""
    sessions={}
    for i,split in enumerate(SPLITS):
        sessions[split]=[]
        for j in range(2):
            rng=np.random.default_rng(501+2*i+j); records=[]; x=np.array([40.,39.,38.,9500.]); start=(2*i+j)*1000000
            for k in range(240):
                target=np.array([42.,41.,40.,8800.])+np.array([6.,5.,4.,-1100.])*np.sin(k/18+j)
                x+=.08*(target-x)+rng.normal(0,[.18,.18,.18,25.]); values=dict(zip(CHANNELS,x.tolist()))
                records.append({'schema':1,'kind':'measurement','source':'hexora:thermal_gate/v3','device':'synthetic',
                                'observed_ms':start+k*1000,'units':dict(UNITS),'values':values})
            sessions[split].append(records)
    return evaluate(sessions,1000,0,16384,'synthetic')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--manifest',type=Path); p.add_argument('--demo',action='store_true'); p.add_argument('--forecast-model',type=Path); p.add_argument('--session',type=Path); p.add_argument('--as-of-ms',type=int); p.add_argument('--ttl-ms',type=int); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    if sum(map(bool,(a.demo,a.manifest,a.forecast_model)))!=1: p.error('choose exactly one mode')
    if a.forecast_model:
        if a.session is None or a.as_of_ms is None or a.ttl_ms is None: p.error('forecast requires session, as-of-ms and ttl-ms')
        model=json.loads(a.forecast_model.read_text(encoding='utf-8-sig'))
        records=[json.loads(line) for line in a.session.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
        result=forecast_last(model,records,a.as_of_ms,a.ttl_ms)
    elif a.demo: result=demo()
    else:
        cfg=json.loads(a.manifest.read_text(encoding='utf-8-sig')); sessions={}; digests=[]; seen=set()
        if set(cfg['splits'])!=set(SPLITS): raise ValueError('manifest splits')
        for s in SPLITS:
            sessions[s]=[]
            for name in cfg['splits'][s]:
                path=a.manifest.parent/name; raw=path.read_bytes(); digest=hashlib.sha256(raw).hexdigest()
                if digest in seen: raise ValueError('duplicate session bytes')
                seen.add(digest); digests.append({'split':s,'sha256':digest})
                sessions[s].append([json.loads(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()])
        result=evaluate(sessions,cfg['cadence_ms'],cfg['tolerance_ms'],cfg['memory_scale_mib'],cfg['kind']); result['input_digests']=digests
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='models'},allow_nan=False))


if __name__=='__main__': main()
