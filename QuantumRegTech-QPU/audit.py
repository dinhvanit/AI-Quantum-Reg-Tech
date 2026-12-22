"""Classical audit of every support, never used to select QPU measurements."""
import itertools,json,csv
import numpy as np
from scipy.optimize import minimize
from pathlib import Path
d=json.loads(Path('case.json').read_text())
rows=[]
for idx in itertools.combinations(range(6),3):
    s=np.array(d['cov'])[np.ix_(idx,idx)]
    a=np.array(d['scores'])[list(idx)]
    def cost(w):
        return d['lam']/2*w@s@w-a@w
    w=np.ones(3)/3
    r=minimize(cost,w,method='SLSQP',bounds=[(.02,.4)]*3,constraints={'type':'eq','fun':lambda z:z.sum()-1},options={'ftol':1e-12})
    assert r.success
    rows.append([' '.join(d['tickers'][j] for j in idx),cost(w),r.fun,*r.x])
rows.sort(key=lambda row:row[1])
with open('audit.csv','w',newline='') as f:
    c=csv.writer(f)
    c.writerow(['tickers','equal_energy','hybrid_energy','w1','w2','w3'])
    c.writerows(rows)
print(rows[:3],min(rows,key=lambda row:row[2]))
