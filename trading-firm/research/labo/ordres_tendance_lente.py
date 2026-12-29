"""
Combien d'ordres par an fait la tendance lente (120/250 jours, 13 marchés) ? Marchés INVENTÉS, aucun vrai prix.
Sert seulement à comparer les frais fixes au gain espéré avec 650 €. Ce n'est pas un essai de stratégie.

    python -m research.labo.ordres_tendance_lente
"""
import numpy as np
rng=np.random.default_rng(20261229); AN=252; N=13; T=AN*400
p=np.cumsum(rng.standard_normal((T,N))*0.0063,axis=0)
def sens(h): 
    s=np.zeros_like(p); s[h:]=np.sign(p[h:]-p[:-h]); return s
w=(sens(120)+sens(250))/2
for nom,x in (('achat et vente à découvert',w),('achat seulement',np.clip(w,0,None))):
    for lib,k in (('5 jours',5),('1 mois',21)):
        y=x[260::k]; d=np.diff(y,axis=0); ans=len(y)*k/AN
        print(f'{nom:28s} revue {lib:8s} ordres/an {np.count_nonzero(d)/ans:5.1f}  dont ventes {np.count_nonzero(d<0)/ans:5.1f}  part investie {np.abs(y).mean():.2f}')
