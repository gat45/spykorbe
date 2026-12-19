"""Generate packed C headers, verify parity, measure latency & fixed runtime RAM."""
import argparse,ctypes as C,json,subprocess,shutil,time
from pathlib import Path
import numpy as np
import orbe_v2_verified as m
import bpe, corpus_full as cf

def export(P,c,out):
    out.mkdir(parents=True,exist_ok=True)
    Q,packed,n=m.quantize(P)
    def ff(x):return format(float(x),".9e")+"f"
    s=["#pragma once","#include <stdint.h>","typedef struct {const uint8_t*q;const float*s;const float*fp;} ow;"]
    for k in ("V","T","d","L","H","F","r","E","p"):s.append(f"#define O{k.upper()} {c[k]}")
    s.append(f'#define OISV2 {int(c["variant"]=="v2")}')
    for k,(a,b) in packed.items():
        if b is None:
            s.append(f"static const float f_{k}[]={{"+",".join(map(ff,a.ravel()))+"};")
            s.append(f"static const ow w_{k}={{0,0,f_{k}}};")
        else:
            s.append(f"static const uint8_t q_{k}[]={{"+",".join(map(str,a.ravel()))+"};")
            s.append(f"static const float s_{k}[]={{"+",".join(map(ff,b.ravel()))+"};")
            s.append(f"static const ow w_{k}={{q_{k},s_{k},0}};")
    fields="g1 b1 q k v o g2 b2 router out bias ple pleproj pleg ate".replace("pleg ate","plegate").split()
    s.append("typedef struct {"+ "".join(f"const ow*{x};" for x in fields)+"const ow*base[OE],*ea[OE],*eb[OE],*ebias[OE];} olayer;")
    s.append("static const olayer layers[OL]={")
    for l in range(c["L"]):
        keys=[f".{x}="+(f"&w_{x}_{l}" if f"{x}_{l}" in P else "0") for x in fields]
        for field,k in [("base","base"),("ea","a"),("eb","b"),("ebias","ebias")]:
            keys.append(f".{field}={{"+",".join(f"&w_{k}_{l}" if k=="base" and c["variant"]=="v2" else f"&w_{k}_{l}_{e}" for e in range(c["E"]))+"}")
        s.append("{"+",".join(keys)+"},")
    s.append("};");(out/"orbe_v2_weights.h").write_text("\n".join(s)+"\n")
    return Q,n

def bench(path,out,reps=64,w4a8=False):
    P,c=m.load(path);Q,n=export(P,c,out);V,T,L=c["V"],c["T"],c["L"]
    for name in ("orbe_v2_runtime.c","orbe_v2_runtime.h"):shutil.copyfile(Path(__file__).with_name(name),out/name)
    lib=out/"runtime.so";subprocess.run(["cc","-O3","-std=c99","-Wall","-Wextra","-Werror","-fPIC","-shared",*(["-DOV_HEAD_W4A8"] if w4a8 else []),str(out/"orbe_v2_runtime.c"),"-lm","-o",str(lib)],check=True)
    dll=C.CDLL(str(lib.resolve()));dll.ov_size.restype=C.c_size_t;dll.ov_reset.argtypes=[C.c_void_p]
    dll.ov_step.argtypes=[C.c_void_p,C.c_int,C.c_void_p,C.c_void_p,C.c_void_p];dll.ov_step.restype=C.c_int
    dll.ov_step_sensor.argtypes=dll.ov_step.argtypes;dll.ov_step_sensor.restype=C.c_int
    ctx=C.create_string_buffer(dll.ov_size());z=np.empty(V,np.float32);routes=np.empty(L,np.int32);rng=np.random.default_rng(42)
    times=[];matches=rtmatch=total=0;err=0.
    for i in range(reps+2):
        seq=rng.integers(0,V,T);sensors=rng.random((1,T,4),dtype=np.float32) if i%2 else np.zeros((1,T,4),np.float32)
        rates=m.snn_rates(sensors);ref,rs=m.forward(Q,seq[None,:],c,rates)
        dll.ov_reset(ctx)
        for t,id in enumerate(seq):
            start=time.perf_counter_ns();rc=dll.ov_step_sensor(ctx,int(id),sensors[0,t].ctypes.data,z.ctypes.data,routes.ctypes.data);ns=time.perf_counter_ns()-start
            assert rc==0
            if i>=2:times.append(ns/1000)
            matches+=int(z.argmax()==ref[0,t].argmax());rtmatch+=int(all(routes[l]==rs[l][t] for l in range(L)));total+=1;err=max(err,float(abs(z-ref[0,t]).max()))
        assert dll.ov_step(ctx,0,None,z.ctypes.data,None)==-1
    assert rtmatch==total and (w4a8 or (matches==total and err<.002)),(matches,rtmatch,total,err)
    dll.ov_reset(ctx);assert dll.ov_step(ctx,-1,None,z.ctypes.data,None)==-1
    # Full held-out language evaluation inside the C runtime, zero sensor rates.
    tok=bpe.load(path.with_suffix(".tokenizer.json"));stories,_=cf.load_full();_,test=cf.split_full(stories);ch=m.chunks(test[:20],tok,T)
    nll=correct=nt=0;bytecount=0
    for seq in ch:
        dll.ov_reset(ctx)
        for t,id in enumerate(seq[:-1]):
            assert dll.ov_step(ctx,int(id),None,z.ctypes.data,None)==0
            y=int(seq[t+1]);e=np.exp(z-z.max());p=e/e.sum()
            nll-=float(np.log2(max(float(p[y]),1e-30)));correct+=int(z.argmax()==y);nt+=1;bytecount+=len(tok["expansions"][str(y)])
    r=dict(c_bpt=nll/nt,c_bpb=nll/bytecount,c_top1=correct/nt,c_eval_tokens=nt,w4a8=w4a8,config=c,params=sum(w.size for w in P.values()),packed_bytes=n,context_bytes=dll.ov_size(),logits_bytes=z.nbytes,route_bytes=routes.nbytes,parity_tokens=total,argmax=matches,route=rtmatch,max_abs_error=err,median_us=float(np.median(times)),p95_us=float(np.percentile(times,95)),mean_tok_s=float(1e6/np.mean(times)),host_only=True)
    (out/"bench.json").write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2));return r
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("checkpoint",type=Path);p.add_argument("out",type=Path);p.add_argument("--w4a8",action="store_true");a=p.parse_args();bench(a.checkpoint,a.out,w4a8=a.w4a8)
