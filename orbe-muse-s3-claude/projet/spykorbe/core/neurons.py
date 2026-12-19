"""Discrete v0.3 dynamics, not canonical biological MN or RF equations."""
import numpy as np
from .state import State


def advance(state, I, kind, decay):
    old = state.s
    v = decay * state.v + I
    a = .95 * state.a
    x = state.x.copy(); y = state.y.copy()
    mn = kind == 2; rf = kind == 3; al = kind == 1
    x[mn] = .72*state.x[mn] + .24*old[mn]
    y[mn] = .96*state.y[mn] - .07*old[mn]
    v[mn] += x[mn] + y[mn]
    c, s = .91*np.cos(.42), .91*np.sin(.42)
    v[rf] = c*state.v[rf] - s*state.x[rf] + I[rf]
    x[rf] = s*state.v[rf] + c*state.x[rf]
    threshold = 1. + a*al
    spike = (state.r == 0) & (v >= threshold)
    blocked = state.r > 0
    return State(np.where(spike | blocked, 0., np.clip(v, -8., 8.)),
                 a + .2*spike*al, np.clip(x, -8., 8.), np.clip(y, -8., 8.),
                 np.where(spike, 2, np.maximum(state.r-1, 0)),
                 spike.astype(np.float64), .9*state.trace + spike, state.ticks+1)
