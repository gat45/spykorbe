"""Separate dense unsigned Orbe Q10 control, not a conversion of float64."""
import numpy as np


def step(weights, prev, drive):
    w,p,d = map(np.asarray,(weights,prev,drive))
    n = len(d)
    if n < 1 or n > 5120 or w.shape != (n,n) or p.shape != (n,4) or d.shape != (n,):
        raise ValueError('Q10 shape')
    if any(a.dtype.kind not in 'ui' or np.any(a<0) or np.any(a>0xffffffff) for a in (w,p,d)):
        raise ValueError('unsigned 32-bit values required')
    if not np.isin(p[:,2],[0,1]).all() or np.any(p[:,1]>640) or np.any(p[:,3]>1024):
        raise ValueError('invalid Q10 state')
    w,p,d = (a.astype(np.uint64) for a in (w,p,d))
    threshold = ((p[:,1]*963)&0xffffffff)>>10
    v = (((p[:,0]*830)&0xffffffff)>>10) + d + w@p[:,2]
    spike = v >= 1024+threshold
    trace = np.minimum(1024,(((p[:,3]*865)&0xffffffff)>>10)+spike*560)
    return np.column_stack((np.where(spike,0,v),np.minimum(640,threshold+spike*142),spike,trace)).astype(np.uint32)
