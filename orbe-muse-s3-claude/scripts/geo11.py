import re,sys,itertools
import numpy as np
s=open(sys.argv[1]).read()
def arr(name):
    m=re.search(r'static const [a-z ]+'+name+r'(\[[0-9]+\])+=\{(.*?)\};',s,re.S)
    return [float(x) for x in re.findall(r'-?[0-9.]+(?:e-?[0-9]+)?f?',m.group(2).replace('f',''))]
V=np.array(arr('vertices')).reshape(18,3); P=np.array(arr('planes'),int).reshape(18,3)
INV=np.array(arr('inverse')).reshape(18,3,3)
m=re.search(r'polygons\[11\]\[7\]=\{(.*?)\};',s,re.S)
faces=[[int(x) for x in g.split(',')][1:] for g in re.findall(r'\{([0-9,]+)\}',m.group(1))]
assert len(faces)==11
E=set()
for f in faces:
    for a,b in zip(f,f[1:]+f[:1]): E.add(tuple(sorted((a,b))))
print('V E F',18,len(E),11,'euler',18-len(E)+11)
c=V.mean(0); bad=0
for fi,f in enumerate(faces):
    pts=V[f]; ctr=pts.mean(0); _,sv,vt=np.linalg.svd(pts-ctr); n=vt[2]
    if np.dot(n,ctr-c)<0: n=-n
    d=np.dot(n,ctr); planar=sv[2]
    # convexity: all vertices on inner side of the face plane
    out=max(np.dot(V,n)-d)
    # winding vs outward normal
    w=np.cross(pts[1]-pts[0],pts[2]-pts[0]); wind=np.sign(np.dot(w,n))
    # each vertex lists face in planes
    memb=all(fi in P[v] for v in f)
    print(f'face {fi:2d} n={len(f)} planarity={planar:.2e} outside={out:+.3f} wind={wind:+.0f} member={memb} dist={d:.3f}')
    bad+= planar>1e-3 or out>1e-3 or not memb
wa=[np.sign(np.dot(np.cross(V[f][1]-V[f][0],V[f][2]-V[f][0]),V[f].mean(0)-c)) for f in faces]
print('winding consistent:',len(set(wa))==1,'bad faces',bad)
r=np.linalg.norm(V-c,axis=1); print('vertex radius min/max',r.min().round(3),r.max().round(3),'centre',c.round(3))
# inverse check: moving plane k by delta moves vertex by inv[k]*delta; verify n_j . inv_k = delta_jk
N=[]
for f in faces:
    pts=V[f]; ctr=pts.mean(0); _,_,vt=np.linalg.svd(pts-ctr); n=vt[2]
    if np.dot(n,ctr-c)<0: n=-n
    N.append(n)
err=0
for i in range(18):
    M=np.array([N[p] for p in P[i]]); err=max(err,np.abs(M@INV[i].T-np.eye(3)).max())
print('inverse max err',round(err,4))
# drift stress: max drift .055 on all faces → convex still?
for trial,dr in [('one face max',None),('random',1)]:
    pass
rng=np.random.default_rng(1); worst=0
for t in range(2000):
    drift=.055*np.sqrt(rng.random(11)*(rng.random()<.5 and 1 or .3))
    W=np.array([V[i]+sum(INV[i][j]*drift[P[i][j]] for j in range(3)) for i in range(18)])
    for fi,f in enumerate(faces):
        n=N[fi]; d=np.dot(n,W[f].mean(0)); worst=max(worst,max(np.dot(W,n)-d))
print('worst non-convexity under drift',round(worst,4))
