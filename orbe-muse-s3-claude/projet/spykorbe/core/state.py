"""Explicit float64 state; snapshots do not contain mutable network weights."""
from dataclasses import dataclass
import numpy as np

@dataclass
class State:
    v: np.ndarray
    a: np.ndarray
    x: np.ndarray
    y: np.ndarray
    r: np.ndarray
    s: np.ndarray
    trace: np.ndarray
    ticks: int = 0

    @classmethod
    def zero(cls, n):
        return cls(*(np.zeros(n) for _ in range(4)), np.zeros(n, dtype=np.int64),
                   np.zeros(n), np.zeros(n))

    def export(self):
        return {k: v.tolist() if isinstance(v, np.ndarray) else v for k, v in vars(self).items()}

    @classmethod
    def restore(cls, data, n):
        if set(data) != {'v','a','x','y','r','s','trace','ticks'}:
            raise ValueError('state fields')
        if type(data['ticks']) is not int or data['ticks'] < 0:
            raise ValueError('ticks')
        arrays = {k: np.asarray(data[k], dtype=np.float64) for k in ('v','a','x','y','r','s','trace')}
        if any(a.shape != (n,) or not np.isfinite(a).all() for a in arrays.values()):
            raise ValueError('state shape or finite check')
        if any(np.any(np.abs(arrays[k]) > 8) for k in ('v','x','y')):
            raise ValueError('state bounds')
        if np.any((arrays['a'] < 0) | (arrays['a'] > 4.000001)) or np.any((arrays['trace'] < 0) | (arrays['trace'] > 10.000001)):
            raise ValueError('trace or adaptation bounds')
        if not np.isin(arrays['r'], [0,1,2]).all() or not np.isin(arrays['s'], [0,1]).all():
            raise ValueError('event bounds')
        if np.any((arrays['r'] > 0) & (arrays['v'] != 0)) or not np.array_equal(arrays['s'] == 1, arrays['r'] == 2):
            raise ValueError('inconsistent refractory state')
        arrays['r'] = arrays['r'].astype(np.int64)
        return cls(**arrays, ticks=data['ticks'])
