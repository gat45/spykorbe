"""Dense reference propagation: W[target, source], previous binary spikes."""
import numpy as np

class Synapses:
    def __init__(self, W, B, sign):
        self.W = np.array(W, dtype=np.float64, copy=True)
        self.B = np.array(B, dtype=np.float64, copy=True)
        self.sign = np.array(sign, dtype=np.float64, copy=True)
        n = len(self.sign)
        if self.W.shape != (n,n) or self.B.shape != (n,4):
            raise ValueError('shape')
        if not all(np.isfinite(a).all() for a in (self.W,self.B,self.sign)) or not np.isin(self.sign,[-1,1]).all():
            raise ValueError('finite or sign')
        if np.any(np.diag(self.W)) or np.any(self.W*self.sign[None,:] < 0):
            raise ValueError('Dale or diagonal')
        for a in (self.W,self.B,self.sign):
            a.setflags(write=False)

    def current(self, spikes, u):
        u = np.asarray(u, dtype=np.float64)
        if u.shape != (4,) or not np.isfinite(u).all() or np.max(np.abs(u)) > 2:
            raise ValueError('invalid bounded input')
        return self.W @ spikes + self.B @ u
