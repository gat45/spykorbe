"""Trainable ORBE V2: shared expert base, actual layer-specific PLE, sparse inference.
NumPy reference, flat checkpoint schema, language-only training (SNN rates zero).
"""
from __future__ import annotations
import argparse, json, math, time, hashlib
from pathlib import Path
import numpy as np
import bpe, corpus_full as cf

def config(V=260,T=16,d=32,L=2,H=2,F=16,r=4,E=4,p=8,variant="v2"):
    c=dict(V=V,T=T,d=d,L=L,H=H,F=F,r=r,E=E,p=p,variant=variant)
    if min(V,T,d,L,H,F,r,E,p)<1 or d%H or variant not in ("v1","v2"): raise ValueError(c)
    return c

def init(c,seed=0):
    V,T,d,L,H,F,r,E,p=[c[k] for k in ("V","T","d","L","H","F","r","E","p")]
    rng=np.random.default_rng(seed)
    def rand(*shape,scale=None): return rng.normal(0,scale or 1/math.sqrt(shape[0]),shape).astype(np.float32)
    P={"wte":rand(V,d,scale=.08),"wpe":rand(T,d,scale=.08),"snn_proj":rand(4,d)}
    for l in range(L):
        k=lambda s:f"{s}_{l}"
        for n in ("q","k","v","o"): P[k(n)]=rand(d,d)
        for n in ("1","2"): P[k("g"+n)]=np.ones(d,np.float32);P[k("b"+n)]=np.zeros(d,np.float32)
        P[k("router")]=rand(d,E); P[k("out")]=rand(F,d);P[k("bias")]=np.zeros(d,np.float32)
        if c["variant"]=="v2":
            P[k("base")]=rand(d,F); P[k("ple")]=rand(V,p,scale=.08)
            P[k("pleproj")]=rand(p,d);P[k("plegate")]=rand(d,1)
        for e in range(E):
            j=lambda s:k(s)+f"_{e}"
            if c["variant"]=="v1": P[j("base")]=rand(d,F)
            P[j("a")]=rand(d,r);P[j("b")]=rand(r,F,scale=.04 if c["variant"]=="v2" else None)
            P[j("ebias")]=np.zeros(F,np.float32)
    P["gf"]=np.ones(d,np.float32);P["bf"]=np.zeros(d,np.float32)
    return P

def norm(x,g,b):
    v=x-x.mean(-1,keepdims=True);inv=1/np.sqrt((v*v).mean(-1,keepdims=True)+1e-5);h=v*inv
    return h*g+b,(h,inv)
def nb(dy,g,cache):
    h,inv=cache;dh=dy*g
    return inv*(dh-dh.mean(-1,keepdims=True)-h*(dh*h).mean(-1,keepdims=True)),(dy*h).sum(0),dy.sum(0)
def soft(x):
    y=np.exp(x-x.max(-1,keepdims=True));return y/y.sum(-1,keepdims=True)
def snn_rates(inputs):
    inputs=np.asarray(inputs,np.float32)
    if inputs.ndim!=3 or inputs.shape[-1]!=4 or not np.isfinite(inputs).all():raise ValueError("invalid SNN input")
    v=np.zeros((len(inputs),8),np.float32);z=np.empty_like(inputs)
    for t in range(inputs.shape[1]):
        v=.9*v+np.repeat(inputs[:,t],2,axis=1);sp=v>.5;v*=~sp;z[:,t]=sp.reshape(len(inputs),4,2).mean(-1)
    return z

def forward(P,ids,c,rates=None,mode="hard",cache=False):
    B,T=ids.shape;d,L,H,F,E=[c[k] for k in ("d","L","H","F","E")];hd=d//H;N=B*T
    if T>c["T"] or ids.min()<0 or ids.max()>=c["V"]:raise ValueError("ids")
    rt=np.zeros((N,4),np.float32) if rates is None else np.asarray(rates,np.float32).reshape(N,4)
    if not np.isfinite(rt).all():raise ValueError("rates")
    x=(P["wte"][ids]+P["wpe"][:T]).reshape(N,d)+rt@P["snn_proj"]
    records=[]; routes=[]
    def heads(z):return z.reshape(B,T,H,hd).transpose(0,2,1,3)
    def flat(z):return z.transpose(0,2,1,3).reshape(N,d)
    for l in range(L):
        k=lambda s:f"{s}_{l}"
        n1,nc1=norm(x,P[k("g1")],P[k("b1")])
        q,kk,v=[heads(n1@P[k(s)]) for s in ("q","k","v")]
        a=soft(np.where(np.triu(np.ones((T,T),bool),1),-1e9,(q@kk.swapaxes(-1,-2))/math.sqrt(hd)))
        att=flat(a@v);x1=x+att@P[k("o")]
        n2,nc2=norm(x1,P[k("g2")],P[k("b2")])
        prob=soft(n2@P[k("router")]);chosen=prob.argmax(-1);routes.append(chosen)
        gates=np.eye(E,dtype=np.float32)[chosen] if mode=="hard" else prob
        # All experts only while training (STE router); inference evaluates selected expert rows.
        shared=n2@P[k("base")] if c["variant"]=="v2" else None
        pre=[];low=[];outs=[];mix=np.zeros((N,F),np.float32)
        for e in range(E):
            j=lambda s:k(s)+f"_{e}"
            idx=slice(None) if cache or mode=="soft" else chosen==e
            xx=n2[idx];lo=xx@P[j("a")]
            pe=(shared[idx] if shared is not None else xx@P[j("base")])+lo@P[j("b")]+P[j("ebias")]
            eo=np.maximum(pe,0) if shared is not None else pe
            mix[idx]+=gates[idx,e:e+1]*eo
            if cache:pre.append(pe);low.append(lo);outs.append(eo)
        x2=x1+mix@P[k("out")]+P[k("bias")]
        ple=None
        if shared is not None:
            emb=P[k("ple")][ids.ravel()];u=emb@P[k("pleproj")]
            gate=1/(1+np.exp(-np.clip(n2@P[k("plegate")],-30,30)))
            x2+=gate*u;ple=(emb,u,gate)
        if cache:records.append((n1,nc1,q,kk,v,a,att,n2,nc2,prob,gates,pre,low,outs,mix,ple))
        x=x2
    z,ncf=norm(x,P["gf"],P["bf"]);logits=(z@P["wte"].T).reshape(B,T,c["V"])
    return (logits,(records,z,ncf,rt,routes)) if cache else (logits,routes)

def loss_grad(P,ids,y,c,mode="soft",rates=None,aux=.01):
    B,T=ids.shape;N=B*T;d,L,H,E=c["d"],c["L"],c["H"],c["E"];hd=d//H
    logits,(rec,z,ncf,rt,routes)=forward(P,ids,c,rates,mode,True)
    p=soft(logits.reshape(N,-1));yf=y.ravel()
    loss=float(-np.log(np.maximum(p[np.arange(N),yf],1e-30)).mean())
    p[np.arange(N),yf]-=1;p/=N
    g={k:np.zeros_like(v) for k,v in P.items()};g["wte"]=p.T@z
    dx,g["gf"],g["bf"]=nb(p@P["wte"],P["gf"],ncf)
    def heads(z):return z.reshape(B,T,H,hd).transpose(0,2,1,3)
    def flat(z):return z.transpose(0,2,1,3).reshape(N,d)
    for l in reversed(range(L)):
        k=lambda s:f"{s}_{l}"
        n1,nc1,q,kk,v,a,att,n2,nc2,prob,gates,pre,low,outs,mix,ple=rec[l]
        g[k("out")]=mix.T@dx;g[k("bias")]=dx.sum(0);dm=dx@P[k("out")].T
        dp=np.stack([(o*dm).sum(-1) for o in outs],-1)
        # Standard softmax derivative, STE for hard routing; balance uses detached assignment.
        freq=np.eye(E,dtype=np.float32)[routes[l]].mean(0)
        if aux:
            loss+=aux*E*float((freq*prob.mean(0)).sum());dp+=aux*E*freq/N
        dr=prob*(dp-(prob*dp).sum(-1,keepdims=True))
        g[k("router")]=n2.T@dr;dn=dr@P[k("router")].T
        for e in range(E):
            j=lambda s:k(s)+f"_{e}"
            de=dm*gates[:,e:e+1]
            if ple is not None:de=de*(pre[e]>0);g[k("base")]+=n2.T@de;dn+=de@P[k("base")].T
            else:g[j("base")]=n2.T@de;dn+=de@P[j("base")].T
            g[j("b")]=low[e].T@de;dl=de@P[j("b")].T;g[j("a")]=n2.T@dl;g[j("ebias")]=de.sum(0);dn+=dl@P[j("a")].T
        if ple is not None:
            emb,u,gate=ple;du=dx*gate;dg=(dx*u).sum(-1,keepdims=True)*gate*(1-gate)
            g[k("pleproj")]=emb.T@du;np.add.at(g[k("ple")],ids.ravel(),du@P[k("pleproj")].T)
            g[k("plegate")]=n2.T@dg;dn+=dg@P[k("plegate")].T
        d1,g[k("g2")],g[k("b2")]=nb(dn,P[k("g2")],nc2);dx1=dx+d1
        g[k("o")]=att.T@dx1;da=heads(dx1@P[k("o")].T)
        dv=a.swapaxes(-1,-2)@da;ds=da@v.swapaxes(-1,-2);ds=a*(ds-(a*ds).sum(-1,keepdims=True))/math.sqrt(hd)
        dq=ds@kk;dk=ds.swapaxes(-1,-2)@q
        dn=np.zeros_like(n1)
        for name,dd in zip(("q","k","v"),(dq,dk,dv)):
            dd=flat(dd);g[k(name)]=n1.T@dd;dn+=dd@P[k(name)].T
        d0,g[k("g1")],g[k("b1")]=nb(dn,P[k("g1")],nc1);dx=dx1+d0
    np.add.at(g["wte"],ids.ravel(),dx);g["wpe"][:T]=dx.reshape(B,T,d).sum(0);g["snn_proj"]=rt.T@dx
    return loss,g

def quantize(P,bits=4):
    Q={};packed={};total=0
    for k,w in P.items():
        if w.ndim<2:
            Q[k]=w.copy();packed[k]=(w.copy(),None);total+=w.nbytes;continue
        f=w.ravel();n=len(f);a=np.pad(f,(0,(-n)%32)).reshape(-1,32);mx=2**(bits-1)-1
        s=np.maximum(abs(a).max(1)/mx,1e-9).astype(np.float32)
        q=np.rint(a/s[:,None]).clip(-mx,mx).astype(np.int8);Q[k]=(q*s[:,None]).ravel()[:n].reshape(w.shape)
        q=q.ravel();raw=((q[::2]&15)|((q[1::2]&15)<<4)).astype(np.uint8) if bits==4 else q
        packed[k]=(raw,s);total+=raw.nbytes+s.nbytes
    return Q,packed,total

def evaluate(P,ch,c,tok):
    nll=correct=nt=nbt=0;counts=np.zeros((c["L"],c["E"]),np.int64)
    lens=np.array([len(tok["expansions"][str(i)]) for i in range(c["V"])])
    for z in np.array_split(ch,max(1,math.ceil(len(ch)/64))):
        logits,route=forward(P,z[:,:-1],c);y=z[:,1:].ravel();p=soft(logits.reshape(-1,c["V"]))
        nll-=np.log2(np.maximum(p[np.arange(len(y)),y],1e-30)).sum(dtype=np.float64)
        correct+=(p.argmax(-1)==y).sum();nt+=len(y);nbt+=lens[y].sum()
        for l,r in enumerate(route):counts[l]+=np.bincount(r,minlength=c["E"])
    return dict(bpt=float(nll/nt),bpb=float(nll/nbt),top1=float(correct/nt),tokens=nt,bytes=int(nbt),routes=counts.tolist())

def save(path,P,c):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(path,meta=np.array(json.dumps({"schema":2,**c})),**P)
def load(path):
    with np.load(path,allow_pickle=False) as f:
        c=json.loads(str(f["meta"]));assert c.pop("schema")==2
        expected=init(c);P={k:f[k] for k in f.files if k!="meta"}
    if set(P)!=set(expected) or any(P[k].shape!=expected[k].shape or P[k].dtype!=np.float32 or not np.isfinite(P[k]).all() for k in P):raise ValueError("invalid checkpoint")
    return P,c

def chunks(stories,tok,T):
    ids=np.array([i for s in stories for i in bpe.encode(s+"\n\n",tok)],np.int64)
    n=(len(ids)-1)//T*T
    return np.lib.stride_tricks.sliding_window_view(ids[:n+1],T+1)[::T].copy()

def train(c,tr,te,tok,epochs,qat,seed,out,batch=16):
    P=init(c,seed);m={k:np.zeros_like(v) for k,v in P.items()};v={k:np.zeros_like(w) for k,w in P.items()};step=0
    result={"config":c,"seed":seed,"params":sum(x.size for x in P.values()),"fp32_bytes":sum(x.nbytes for x in P.values()),"initial":evaluate(P,te,c,tok),"history":[]}
    start=time.monotonic()
    for ep in range(epochs+qat):
        rng=np.random.default_rng(seed+ep);order=rng.permutation(len(tr));ls=[];mode="soft" if ep==0 and epochs>1 else "hard";lr=.0015 if ep<epochs else .0003
        for i in range(0,len(order),batch):
            ch=tr[order[i:i+batch]];W=quantize(P)[0] if ep>=epochs else P
            loss,g=loss_grad(W,ch[:,:-1],ch[:,1:],c,mode);ls.append(loss);step+=1
            if not np.isfinite(loss) or not all(np.isfinite(a).all() for a in g.values()):raise RuntimeError("nonfinite")
            gn=math.sqrt(sum(float((a*a).sum()) for a in g.values()));scale=min(1.,1./max(gn,1e-8))
            for k in P:
                a=g[k]*scale;m[k]=.9*m[k]+.1*a;v[k]=.999*v[k]+.001*a*a
                P[k]-=lr*(m[k]/(1-.9**step))/(np.sqrt(v[k]/(1-.999**step))+1e-8)
        row=dict(epoch=ep+1,mode=mode,qat=ep>=epochs,loss=float(np.mean(ls)),fp32=evaluate(P,te,c,tok),q4=evaluate(quantize(P)[0],te,c,tok))
        result["history"].append(row);print(c["variant"],seed,row["epoch"],"fp32",row["fp32"]["bpt"],"q4",row["q4"]["bpt"],flush=True)
    Q,packed,n=quantize(P);result.update(steps=step,seconds=time.monotonic()-start,q4_bytes=n,fp32=evaluate(P,te,c,tok),q4=evaluate(Q,te,c,tok))
    save(out,P,c);reloaded,rc=load(out);assert all(np.array_equal(P[k],reloaded[k]) for k in P)
    return result

def main():
    a=argparse.ArgumentParser();a.add_argument("--epochs",type=int,default=3);a.add_argument("--qat",type=int,default=1);a.add_argument("--vocab",type=int,default=260);a.add_argument("--T",type=int,default=16);a.add_argument("--d",type=int,default=32);a.add_argument("--layers",type=int,default=2);a.add_argument("--heads",type=int,default=2);a.add_argument("--expert",type=int,default=16);a.add_argument("--rank",type=int,default=4);a.add_argument("--experts",type=int,default=4);a.add_argument("--ple",type=int,default=8);a.add_argument("--seed",type=int,default=0);a.add_argument("--batch",type=int,default=16);a.add_argument("--train-stories",type=int,default=100);a.add_argument("--test-stories",type=int,default=20);a.add_argument("--out",type=Path,default=Path("artifacts/orbe_v2_trained.npz"));a.add_argument("--variant",choices=["v1","v2"],default="v2");a.add_argument("--quick",action="store_true");args=a.parse_args()
    if args.batch<1 or args.epochs<1 or args.qat<0 or not 1<=args.train_stories<=900 or not 1<=args.test_stories<=100: a.error("invalid training budget")
    stories,sha=cf.load_full();ts,es=cf.split_full(stories);ts=ts[:args.train_stories];es=es[:args.test_stories];tok=bpe.train_bpe(ts,args.vocab)
    c=config(tok["vocab_size"],args.T,args.d,args.layers,args.heads,args.expert,args.rank,args.experts,args.ple,args.variant)
    tr,te=chunks(ts,tok,args.T),chunks(es,tok,args.T);r=train(c,tr,te,tok,1 if args.quick else args.epochs,0 if args.quick else args.qat,args.seed,args.out,args.batch)
    r.update(corpus_sha256=sha,train_stories=len(ts),test_stories=len(es),train_tokens=int(len(tr)*args.T),tokenizer_sha256=hashlib.sha256(json.dumps(tok,sort_keys=True).encode()).hexdigest())
    bpe.save(tok,args.out.with_suffix(".tokenizer.json"));args.out.with_suffix(".json").write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=="__main__":main()
