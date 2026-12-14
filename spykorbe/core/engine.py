"""CPU float64 reference. Fixed topology; no device actions or adaptive weights."""
import hashlib
import numpy as np
from ..topology import make_weights, rewire
from .state import State
from .synapses import Synapses
from .neurons import advance

VARIANTS = ('lif_fast', 'lif_mid', 'lif_slow', 'lif_multi_tau', 'alif', 'mixed', 'mixed_no_cross', 'mixed_no_recurrence', 'mn', 'rf', 'lif_matched_tau', 'mixed_within', 'mixed_ring', 'mixed_small_world', 'mixed_modular')

class Cortex:
    def __init__(self, variant='mixed', seed=11, n=100):
        if variant not in VARIANTS or type(n) is not int or n < 24 or n % 4:
            raise ValueError('variant or population (multiple of four, >=24)')
        self.variant, self.seed, self.n = variant, seed, n
        W, B, sign = make_weights(seed, n=n)
        self.kind = np.arange(n) % 4 if variant.startswith('mixed') else np.zeros(n, dtype=int)
        if variant in ('alif','mn','rf'):
            self.kind.fill({'alif':1,'mn':2,'rf':3}[variant])
        self.decay = np.full(n, {'lif_fast': .6, 'lif_slow': .96}.get(variant, .82))
        if variant == 'lif_multi_tau':
            self.decay = np.resize([.6,.82,.91,.96], n)
        if variant.startswith('mixed') or variant == 'lif_matched_tau':
            self.decay = np.resize([.6,.91,.82,.82], n)
        topologies = {'mixed_within':'within','mixed_ring':'ring','mixed_small_world':'small_world','mixed_modular':'modular'}
        if variant in topologies:
            W = rewire(W, seed+100000, topologies[variant], self.kind)
        if variant == 'mixed_no_cross':
            W *= self.kind[:,None] == self.kind[None,:]
        if variant == 'mixed_no_recurrence':
            W.fill(0)
        self.synapses = Synapses(W,B,sign)
        self.kind.setflags(write=False); self.decay.setflags(write=False)
        h = hashlib.sha256()
        for a in (W,B,sign,self.kind,self.decay):
            h.update(np.asarray(a, dtype='<f8').tobytes())
        self.fingerprint = h.hexdigest()
        self.reset()

    def reset(self):
        self.state = State.zero(self.n)

    def step(self, u):
        I = self.synapses.current(self.state.s, u)
        self.state = advance(self.state,I,self.kind,self.decay)
        return self.state.s.copy()

    def encode(self, obs):
        self.reset()
        rows = []
        for u in obs:
            self.step(u); rows.append(self.state.trace.copy())
        return np.asarray(rows).reshape(-1,self.n)

    def snapshot(self):
        return {'schema':1,'variant':self.variant,'seed':self.seed,'n':self.n,
                'fingerprint':self.fingerprint,'state':self.state.export()}

    def restore(self, snapshot):
        expected = self.snapshot(); expected.pop('state')
        if {k:v for k,v in snapshot.items() if k != 'state'} != expected:
            raise ValueError('incompatible snapshot')
        state = State.restore(snapshot['state'],self.n)
        self.state = state
