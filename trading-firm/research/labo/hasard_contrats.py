"""Combien de candidates le hasard donne-t-il au tri `tri_contrats.py` ? Sens de chaque heure tiré à pile ou face. 200 mondes, 5 minutes."""


import numpy as np, pandas as pd
from multiprocessing import Pool
from pathlib import Path

from research.labo import tri_contrats as tc
u=tc.usine; u.VIVANT=Path("/tmp/tri_contrats")
P0=tc.prix_du_depot(); A,R=u.charger_activite(),u.charger_reseau()
def monde(g):
    """Sens de chaque heure tiré à pile ou face, le même pour les 5 monnaies ; agitation, volume et hausse moyenne gardés."""
    rng=np.random.default_rng(g); s=rng.choice([-1,1],len(P0['BTC'])); P={}
    for m,d in P0.items():
        c=np.log(d.c.to_numpy()); pc=np.r_[c[0],c[:-1]]; mu=(c[-1]-c[0])/len(c)
        o,h,l,x=[np.log(d[k].to_numpy())-pc for k in 'ohlc']
        x2=(x-mu)*s+mu; o2=o*s; hi=np.where(s>0,h,-l); lo=np.where(s>0,l,-h)
        hi=np.maximum(np.maximum(hi,x2),o2); lo=np.minimum(np.minimum(lo,x2),o2)
        cc=np.cumsum(x2)+c[0]; b=np.r_[c[0],cc[:-1]]
        P[m]=pd.DataFrame({'o':np.exp(b+o2),'h':np.exp(b+hi),'l':np.exp(b+lo),'c':np.exp(cc),'v':d.v.to_numpy()},index=d.index)
    P=u.enrichir(P,A,R); ps=[]; n=0
    for f,p in u.CATALOGUE:
        z=tc.mesurer(tc.preparer(lambda d:f(d,*p),P),tc.COUT,tc.FINANCEMENT); n+=tc.candidate(z); ps.append(z['p'])
    return n,min(ps),sum(q<.01 for q in ps)
if __name__=='__main__':
    import os,time; t=time.time()
    with Pool(os.cpu_count()) as pool: Z=np.array(pool.map(monde,range(200),chunksize=2))
    n=Z[:,0]
    print('mondes',len(Z),'candidates en moyenne',n.mean(),'mondes avec au moins 1',(n>0).mean(),'au moins 9',(n>=9).mean(),'max',n.max(),'p min <= 0.00054',(Z[:,1]<=.00054).mean(),round(time.time()-t))
