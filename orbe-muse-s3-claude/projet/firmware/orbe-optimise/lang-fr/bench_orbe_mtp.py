"""Frozen V2, experimental second-token draft. Not a speculative speed benchmark."""
import argparse,json,math
from pathlib import Path
import numpy as np
import orbe_v2_verified as m
import bpe,corpus_full as cf

def main():
    a=argparse.ArgumentParser();a.add_argument("checkpoint",type=Path);a.add_argument("--out",type=Path,default=Path("results/v2_mtp"));a.add_argument("--epochs",type=int,default=5);a.add_argument("--rank",type=int,default=8);args=a.parse_args()
    P,c=m.load(args.checkpoint);P=m.quantize(P)[0];tok=bpe.load(args.checkpoint.with_suffix(".tokenizer.json"));stories,sha=cf.load_full();train,test=cf.split_full(stories);tr=m.chunks(train[:100],tok,c["T"]);te=m.chunks(test[:20],tok,c["T"])
    V,d=c["V"],c["d"];rng=np.random.default_rng(42);A=rng.normal(0,.1,(d,args.rank)).astype(np.float32);B=rng.normal(0,.1,(args.rank,d)).astype(np.float32)
    def get(ch):
        hs=[];ys=[]
        for i in range(0,len(ch),64):
            chb=ch[i:i+64];_,(_,z,*_)=m.forward(P,chb[:,:-1],c,cache=True)
            hs.append(z.reshape(len(chb),c["T"],d)[:,:-1].reshape(-1,d));ys.append(chb[:,2:].ravel())
        return np.concatenate(hs),np.concatenate(ys)
    H,Y=get(tr);hv,yv=get(te);W=P["wte"]
    for ep in range(args.epochs):
        order=rng.permutation(len(Y))
        for i in range(0,len(Y),128):
            idx=order[i:i+128];h=H[idx];y=Y[idx];lo=h@A;p=m.soft((lo@B)@W.T);p[np.arange(len(y)),y]-=1;p/=len(y);dz=p@W;ga=h.T@(dz@B.T);gb=lo.T@dz
            A-=.04*ga;B-=.04*gb
    Q,_,size=m.quantize({"A":A,"B":B});A,B=Q["A"],Q["B"]
    pred=[];nll=0.
    for i in range(0,len(yv),512):
        p=m.soft((hv[i:i+512]@A@B)@W.T);y=yv[i:i+512];pred.extend(p.argmax(-1));nll-=np.log2(np.maximum(p[np.arange(len(y)),y],1e-30)).sum(dtype=np.float64)
    # Greedy verification on held-out prefixes, target generates t+1 then t+2.
    # No hidden/teacher future leakage; prefix positions identical in both calls.
    n=0;ok=0;first=0
    for t in (3,7,11,14):
        ids=te[:256,:t];l,(_,z,*_)=m.forward(P,ids,c,cache=True);h=z.reshape(len(ids),t,d)[:,-1];draft=((h@A@B)@W.T).argmax(-1)
        token=l[:,-1].argmax(-1);ref=m.forward(P,np.concatenate([ids,token[:,None]],axis=1),c)[0][:,-1].argmax(-1)
        ok+=int((draft==ref).sum());n+=len(ids);first+=int((token==te[:256,t]).sum())
    args.out.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(args.out/"mtp_head.npz",A=A,B=B)
    r=dict(corpus_sha256=sha,rank=args.rank,params=int(A.size+B.size),q4_bytes=size,test_tokens=len(yv),second_token_top1=float(np.mean(np.asarray(pred)==yv)),second_token_bpt=nll/len(yv),greedy_acceptance=ok/n,accepted=ok,verified=n,first_target_top1=first/n,extra_head_mac=int(d*args.rank+args.rank*d+V*d),target_head_mac=V*d,note="Frozen target, independent t+2 head, Q4 draft; no parallel verify runtime, no speedup claimed.")
    (args.out/"mtp.json").write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=="__main__":main()
