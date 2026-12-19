import numpy as np,re,sys
exec(open('geo11.py').read().split('# drift stress')[0])
# shortest edge at rest and under the worst single-face push (edge collapse = topology change)
for k in (.10,.15,.20):
    worst=9
    for f in range(11):
        drift=np.zeros(11); drift[f]=k
        W=np.array([V[i]+sum(INV[i][j]*drift[P[i][j]] for j in range(3)) for i in range(18)])
        worst=min(worst,min(np.linalg.norm(W[a]-W[b]) for a,b in E))
    print('k',k,'shortest edge',round(worst,3),'rest shortest',round(min(np.linalg.norm(V[a]-V[b]) for a,b in E),3))
