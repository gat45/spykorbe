"""Bounded CPU reference for directed flag-complex counts. Standard library only.
This does not simulate learning or benchmark a GPU. Counts ordered simplices, not
maximal cliques or Betti numbers. No source inputs are modified.
"""
from itertools import permutations
from math import comb, factorial, prod, sqrt, log, log1p
from random import Random
import json, hashlib, pathlib, sys

def count_directed(n, edges, max_dim=11, budget=1_000_000):
    if n < 0 or max_dim < 0 or budget <= 0:
        raise ValueError('invalid bounds')
    adj = [0]*n
    for u,v in edges:
        if not (0 <= u < n and 0 <= v < n):
            raise ValueError('vertex out of range')
        if u != v:
            adj[u] |= 1<<v
    counts=[0]*(max_dim+1)
    witness=None
    visits=0
    def visit(path,candidates):
        nonlocal visits,witness
        if visits >= budget:
            return False
        visits+=1
        d=len(path)-1
        counts[d]+=1
        if d==max_dim:
            if witness is None:
                witness=list(path)
            return True
        while candidates:
            bit=candidates & -candidates
            candidates ^= bit
            v=bit.bit_length()-1
            # Only the current choice is consumed by this loop. Other children
            # must still see earlier siblings as potential successors.
            new_candidates=adj[v]
            for u in path:
                new_candidates &= adj[u]
            if not visit(path+(v,),new_candidates):
                return False
        return True
    complete=True
    for u in range(n):
        if not visit((u,),adj[u]):
            complete=False
            break
    return {'counts':counts,'complete':complete,'visits':visits,'witness':witness}

def brute(n,edges,max_dim):
    e=set(edges)
    return [sum(all((s[i],s[j]) in e for i in range(len(s)) for j in range(i+1,len(s))) for s in permutations(range(n),d+1)) for d in range(max_dim+1)]

def spectrum(vals):
    q=[(x/max(vals))**2 for x in vals]
    m=len(q); c=sum(q); a=c/m; r=c*c/sum(x*x for x in q)
    return {'rank_participation':r,'r_norm':r/m,'A_w':a,'SC':c,'QR':.4*(1-r/m)+.3*min(log1p(10*a)/log(100),1)+.3*min(c/50,1)}

def run():
    cases={
      '12_node_transitive':(12,[(i,j) for i in range(12) for j in range(i+1,12)],11),
      '12_node_missing_edge':(12,[(i,j) for i in range(12) for j in range(i+1,12) if (i,j)!=(0,11)],11),
      '12_node_chain':(12,[(i,i+1) for i in range(11)],11),
      '3_node_directed_cycle':(3,[(0,1),(1,2),(2,0)],2),
      '3_node_bidirectional':(3,[(i,j) for i in range(3) for j in range(3) if i!=j],2),
      'empty':(3,[],2)
    }
    results={k:count_directed(n,e,d) for k,(n,e,d) in cases.items()}
    assert results['12_node_transitive']['counts']==[comb(12,k) for k in range(1,13)]
    assert results['12_node_missing_edge']['counts'][-1]==0
    assert results['12_node_chain']['counts']==[12,11]+[0]*10
    assert results['3_node_directed_cycle']['counts']==[3,3,0]
    assert results['3_node_bidirectional']['counts']==[3,6,6]
    assert results['empty']['counts']==[3,0,0]
    for key,(n,e,d) in cases.items():
        assert results[key]['complete']
        w=results[key]['witness']
        if w is not None:
            assert len(set(w))==len(w) and all((w[i],w[j]) in set(e) for i in range(len(w)) for j in range(i+1,len(w)))
    # Compare against a separately implemented permutation oracle for 100 random directed graphs.
    rng=Random(42)
    for i in range(100):
        n=6; d=5
        e=[(u,v) for u in range(n) for v in range(n) if u!=v and rng.random()<rng.random()]
        a=count_directed(n,e,d)
        assert a['complete'] and a['counts']==brute(n,e,d),i
    # Relabeling test: reversing labels must preserve ordered counts.
    n,e,d=cases['12_node_transitive']
    assert count_directed(n,[(n-1-i,n-1-j) for i,j in e],d)['counts']==results['12_node_transitive']['counts']
    limited=count_directed(n,e,d,budget=50)
    assert not limited['complete'] and limited['visits']==50
    # Calculation of a QR upper bound for the supplied definitions.
    a=(3/(.4*log(100))-1)/10
    qr_max=.7-.4*a+.3*log1p(10*a)/log(100)
    spectra={'rank1':spectrum([1]+[0]*999),'flat':spectrum([1]*1000),'rank63':spectrum([1]*63+[0]*937)}
    assert qr_max<.8 and all(v['QR']<=qr_max+1e-12 for v in spectra.values())
    # Independent ordered arc model only, not a learned or biological network.
    n=8192;p=.15;E=1_200_000
    memory={'N':n,'edges_proposed':E,'density_proposed':E/(n*(n-1)), 'edges_at_15_percent_expected':p*n*(n-1),'matrix_f32_bytes':4*n*n,'csr_three_edge_arrays_bytes':4*(n+1)+12*E,'csr_15_percent_bytes_approx':4*(n+1)+12*round(p*n*(n-1)),'adj_bitset_bytes':4*n*((n+31)//32),'ring_15ms_dt_0_5ms_bytes':4*n*31,'K_proposed':(E/n)/sqrt(n),'K_15_percent':p*(n-1)/sqrt(n)}
    null={'p':p,'specified_order_probability':p**66,'expected_ordered_n5000':prod(range(5000-11,5001))*p**66,'expected_ordered_n8192':prod(range(8192-11,8193))*p**66,'expected_ordered_n8192_at_proposed_density':prod(range(8192-11,8193))*(E/(n*(n-1)))**66,'one_12_node_transitive_expected_faces':[comb(12,k) for k in range(1,13)],'bidirectional_12_node_dim11':factorial(12)}
    return {'tests':results,'oracle_random_graphs_passed':100,'relabeling_passed':True,'budget_result':limited,'qr_upper_bound':qr_max,'qr_max_A_w':a if isinstance(a,float) else (3/(.4*log(100))-1)/10,'spectra':spectra,'memory':memory,'null_model':null}

if __name__=='__main__':
    print(json.dumps(run(),indent=2,allow_nan=False))
