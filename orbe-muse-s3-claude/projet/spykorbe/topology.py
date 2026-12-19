"""Deterministic directed fixed-budget topologies for SPYKORBE.

Convention: W[target, source]. A source's sign is invariant. Ring and
small-world here are directed experimental analogues, not the original
undirected Watts-Strogatz model. No claim of small-worldness or optimality.
"""
from collections import deque
import numpy as np


def make_weights(seed, n=100, degree=5):
    """Preserve the previous prototype's exact RNG sequence."""
    if n < 2 or not 1 <= degree < n:
        raise ValueError('invalid degree or population')
    rng = np.random.default_rng(seed)
    W = np.zeros((n, n), dtype=np.float64)
    sign = np.where(np.arange(n) % 5 == 0, -1.0, 1.0)
    for j in range(n):
        targets = rng.choice(np.delete(np.arange(n), j), degree, replace=False)
        W[targets, j] = sign[j] * rng.uniform(.025, .16, degree)
    B = rng.uniform(-.45, .55, (n, 4))
    return W, B, sign


def rewire(W, seed, mode, groups=None, p=0.2, cross=1):
    """Keep every source's outdegree and exact signed weight multiset.

    within: zero inter-group arcs. modular: exactly `cross` inter-group
    arcs per source. ring: nearest alternating neighbors. small_world:
    directed ring with independently selected arcs rewired without collisions.
    Groups and node positions are explicit experimental labels.
    """
    W = np.asarray(W, dtype=float)
    if W.ndim != 2 or W.shape[0] != W.shape[1] or not np.isfinite(W).all():
        raise ValueError('invalid matrix')
    n = len(W)
    if n < 2 or np.any(np.diag(W)) or not 0 <= p <= 1:
        raise ValueError('invalid graph or p')
    if np.any((W > 0).any(0) & (W < 0).any(0)):
        raise ValueError('mixed signs in source column')
    if mode not in {'within','modular','ring','small_world'}:
        raise ValueError('unknown topology')
    ids = np.arange(n)
    if mode in {'within','modular'}:
        groups = np.asarray(groups)
        if groups.shape != (n,):
            raise ValueError('invalid group labels')
    rng = np.random.default_rng(seed)
    out = np.zeros_like(W)
    for j in range(n):
        vals = W[W[:,j] != 0,j]
        k = len(vals)
        if mode in {'within','modular'}:
            c = 0 if mode == 'within' else cross
            if not isinstance(c, (int, np.integer)) or not 0 <= c <= k:
                raise ValueError('invalid cross degree')
            local = ids[(groups == groups[j]) & (ids != j)]
            other = ids[groups != groups[j]]
            if k-c > len(local) or c > len(other):
                raise ValueError('infeasible fixed-degree partition')
            dest = np.concatenate((rng.choice(local,k-c,replace=False), rng.choice(other,c,replace=False))) if c else rng.choice(local,k,replace=False)
        else:
            dest = []
            for d in range(1,n):
                for i in ((j+d)%n,(j-d)%n):
                    if i != j and i not in dest and len(dest) < k:
                        dest.append(i)
                if len(dest) == k:
                    break
            if mode == 'small_world':
                for q in range(k):
                    if rng.random() < p:
                        candidates = [i for i in range(n) if i != j and i not in dest]
                        if candidates:
                            dest[q] = int(rng.choice(candidates))
            dest = np.asarray(dest, dtype=int)
        out[dest,j] = vals
    return out


def metrics(W, groups=None):
    """Exact directed reachability and path mean over reachable pairs.

    Clustering is explicitly on the undirected projection, not directed
    clustering. K is degree/sqrt(N), not a criticality measure.
    """
    A = np.asarray(W) != 0
    if A.ndim != 2 or A.shape[0] != A.shape[1] or len(A)<2 or np.any(np.diag(A)):
        raise ValueError('invalid adjacency')
    n=len(A); e=int(A.sum()); reachable=0; length=0
    adj=[np.flatnonzero(A[:,j]) for j in range(n)]
    for src in range(n):
        d={src:0}; q=deque([src])
        while q:
            j=q.popleft()
            for dst in adj[j]:
                dst=int(dst)
                if dst not in d:
                    d[dst]=d[j]+1; q.append(dst)
        reachable+=len(d)-1;length+=sum(d.values())
    U=A|A.T; clustering=[]
    for j in range(n):
        neigh=np.flatnonzero(U[j]); k=len(neigh)
        clustering.append(float(U[np.ix_(neigh,neigh)].sum())/(k*(k-1)) if k>1 else 0.)
    result={'nodes':n,'edges':e,'density':e/(n*(n-1)), 'outdegree_mean':e/n,
            'outdegree_min':int(A.sum(0).min()),'outdegree_max':int(A.sum(0).max()),
            'K':e/n/np.sqrt(n),'reachable_fraction':reachable/(n*(n-1)),
            'mean_reachable_path':length/reachable if reachable else None,
            'clustering_undirected_projection':float(np.mean(clustering))}
    if groups is not None:
        g=np.asarray(groups)
        if g.shape!=(n,): raise ValueError('invalid group labels')
        result['cross_edges']=int((A & (g[:,None]!=g[None,:])).sum())
    return result
