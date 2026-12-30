"""
Puissance du tri de l'usine sur les 20 stratégies du 30/12/2026, avec des prix et des usages INVENTÉS (aucun vrai prix lu).
Un avantage est ajouté à la règle `adresses_28_0` : combien de fois le tri le voit-il ? Environ 6 minutes.
    python research/labo/puissance_usine.py        (depuis trading-firm/)
"""
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ICI / "tests"), str(ICI.parent / "societe" / "robot")]
import usine,numpy as np,pandas as pd
from test_usine import activite
from multiprocessing import Pool
I=pd.date_range(usine.CHARGE,usine.FIN,freq="h",inclusive="left")
def monde(g,effet,hausse):
    rng=np.random.default_rng(5000+g); com=rng.standard_t(4,len(I))/2**.5*.007
    act={m:activite(1000*g+k) for k,m in enumerate("ABCDE")}
    prix={}
    for m in act:
        r=.8*com+.6*rng.standard_t(4,len(I))/2**.5*.007+hausse/8766
        base=pd.DataFrame({"c":1.0},index=I)
        if effet:
            f=usine.enrichir({m:base.assign(c=1.0)},{m:act[m]})[m]
            pos=np.r_[0,usine.adresses(f,28,0)[:-1]]
            r=r+(pos-pos.mean())*effet/168
        c=100*np.exp(np.cumsum(r)); o=np.r_[100,c[:-1]]
        prix[m]=pd.DataFrame({"o":o,"h":np.maximum(o,c),"l":np.minimum(o,c),"c":c,"v":1.0},index=I)
    return usine.enrichir(prix,act)
def un(a):
    m=monde(*a); return a[1:],[usine.nom(f,p) for f,p in usine.CATALOGUE[131:151] if "CAND" in usine.essayer(f,p,m)["avis"]]
if __name__=="__main__":
    T=[(g,0,h) for h in(0,.6) for g in range(60)]+[(g,e,0) for e in(.01,.02,.03,.04) for g in range(40)]
    from collections import defaultdict; D=defaultdict(list)
    with Pool() as P:
        for k,v in P.imap_unordered(un,T): D[k].append(v)
    for k,v in sorted(D.items()): print("effet/semaine, hausse/an",k,"mondes",len(v),"avec >=1 candidate",sum(map(bool,v)),"adresses_28_0 trouvée",sum("adresses_28_0" in x for x in v), "candidates totales",sum(map(len,v)))
