"""Causal fixed-size top1 ngram table, not a learned Engram.
Train only on 900 original train stories, evaluate same 100 held-out stories.
Packed record: exact 32-bit key incl order, uint16 token, uint8 confidence, uint8 count.
One entry per context, longest available match; fixed interpolation weights.
"""
import argparse, ctypes as C, json, math, struct, subprocess, time
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np
from bench_fusion import data, CFG
from checkpoint_fusion import load_packed
import orbe_fusion_v1 as fusion

def key(seq):
    k=len(seq)<<30
    for i,t in enumerate(seq): k |= int(t)<<(10*i)
    return k
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--model",type=Path,default=Path("artifacts/fusion/fusion_cortex_q4_packed.npz"));ap.add_argument("--out",type=Path,default=Path("results/ngram"));a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    libpath=a.out/"libngram.so";root=Path(__file__).parent
    subprocess.run(["cc","-std=c99","-O3","-Wall","-Wextra","-Werror","-shared","-fPIC",str(root/"ngram_lookup.c"),"-o",str(libpath)],check=True)
    lib=C.CDLL(str(libpath.resolve()));fn=lib.orbe_ngram_lookup;fn.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t,C.POINTER(C.c_uint16),C.POINTER(C.c_uint8)];fn.restype=C.c_int
    train,test,tok,X,Y,sha=data()
    counters=defaultdict(Counter)
    for row in X:
        for i in range(1,len(row)):
            for n in range(1,min(3,i)+1):
                counters[key(row[i-n:i])][int(row[i])]+=1
    entries=[]
    for k,c in counters.items():
        t,h=c.most_common(1)[0]; total=sum(c.values()); conf=h/total
        if h>=3 and conf>=.30:
            entries.append((k,t,round(conf*255),min(total,255),h))
    entries.sort(key=lambda e:(-e[4],-e[2],e[0]))
    P=load_packed(a.model)
    probs=[]
    for i in range(0,len(Y),16):
        z=fusion.forward(P,Y[i:i+16,:-1],*CFG,kv16=True)
        z=z-z.max(-1,keepdims=True);q=np.exp(z);q/=q.sum(-1,keepdims=True);probs.append(q)
    prob=np.concatenate(probs).reshape(-1,1024);targets=Y[:,1:].ravel()
    top=prob.argmax(1);actual=prob[np.arange(len(targets)),targets]
    tokenbytes=np.array([len(tok['expansions'][str(i)]) for i in range(1024)])
    nbytes=int(tokenbytes[targets].sum())
    def bpb(p):return float(-np.log2(np.maximum(p,1e-30)).sum()/nbytes)
    out={'corpus_sha256':sha,'tokens':len(targets),'bytes':nbytes,'base_bpb':bpb(actual),'base_top1':float(np.mean(top==targets)),'eligible_entries':len(entries),'tables':[]}
    for size in (4096,8192,16384):
        tab={e[0]:e[1:4] for e in entries[:size]}
        chosen=[];conf=[]
        start=time.perf_counter()
        for row in Y:
            for i in range(1,len(row)):
                hit=None
                for n in range(min(3,i),0,-1):
                    hit=tab.get(key(row[i-n:i]))
                    if hit:break
                chosen.append(hit[0] if hit else -1);conf.append(hit[1]/255 if hit else 0)
        elapsed=time.perf_counter()-start
        chosen=np.array(chosen);conf=np.array(conf,np.float32);mask=chosen>=0;safe=np.maximum(chosen,0)
        packed=b"".join(struct.pack("<IHBB",k,*v) for k,v in sorted(tab.items()))
        (a.out/f"ngram_{size}.bin").write_bytes(packed)
        table=C.create_string_buffer(packed);pp=0;matches=0
        start_c=time.perf_counter()
        for row in Y:
            row=row.astype(np.uint16)
            for i in range(1,len(row)):
                token=C.c_uint16();q=C.c_uint8()
                rc=fn(table,len(tab),row.ctypes.data,i,C.byref(token),C.byref(q))
                assert rc in (0,1)
                assert (token.value if rc else -1)==chosen[pp]
                assert abs((q.value/255 if rc else 0)-conf[pp])<1e-6
                pp+=1;matches+=1
        c_time=time.perf_counter()-start_c
        r={'entries':len(tab),'packed_bytes':8*len(tab),'lookup_coverage':float(mask.mean()),'draft_target_accuracy_on_hit':float(np.mean(chosen[mask]==targets[mask])),'draft_agreement_with_greedy_on_hit':float(np.mean(chosen[mask]==top[mask])),'python_lookup_us_per_token':elapsed/len(targets)*1e6,'c_parity_matches':matches,'c_host_ctypes_us_per_token':c_time/len(targets)*1e6,'mix':[]}
        for alpha in (.25,.5):
            w=alpha*conf
            p=(1-w)*actual+w*(chosen==targets)
            score=(1-w)*prob[np.arange(len(targets)),safe]+w
            old=(1-w)*prob[np.arange(len(targets)),top]
            new=np.where(mask&(score>old),chosen,top)
            r['mix'].append({'alpha':alpha,'bpb':bpb(p),'top1':float(np.mean(new==targets))})
        out['tables'].append(r)
    (a.out/'ngram_lookup.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main()
