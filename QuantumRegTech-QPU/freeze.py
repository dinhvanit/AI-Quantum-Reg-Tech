"""Run from project root with backend/.venv/bin/python after npm run data."""
import os, sys, json
from pathlib import Path
from datetime import date,timedelta
import numpy as np
sys.path.insert(0,str(Path.cwd()/'backend'))
os.environ['MARKET_DATABASE_URL']=''
from app.services import portfolio_optimizer as po, qubo_solver as qs
d=po.load_data_file('financial_engine.json')
yr=2025
t='VNM SAB MCM DBC PAN QNS'.split()
rr={r['ticker']:r for r in d['records'] if r['dataYear']==yr}
cut=date.fromisoformat(rr[t[0]]['decisionDate'])
assert all(rr[s]['decisionDate']==str(cut) for s in t)
c=[rr[s]['calculated'] for s in t]
a=np.array([v['returns']['capmExpected']+.30*v['esg']['total']-.25*v['altman']['rFinTotal'] for v in c])
sig,_,var,_,win=po._annualized_covariance(po._load_prices(),t,yr,cut-timedelta(days=1))
lam=float(d['params']['market'][str(yr)]['marketRiskPremium'])/var
idx=qs.top_candidates(a,6)
a,sig,t=a[idx],sig[np.ix_(idx,idx)],[t[i] for i in idx]
q,b,_=qs.build_qubo(a,sig,lam,3)
z=qs.qaoa_simulate(q,b,3,layers=1,restarts=6,maxiter=100,seed=205)
sa=qs.simulated_annealing(q,b,3,seed=205,steps=100,restarts=3)
out=dict(year=yr,decision=str(cut),window=win,tickers=t,scores=a.tolist(),cov=sig.tolist(),lam=lam,k=3,angles=z['parameters'],p_cpu=z['probabilityOptimal'],sa_energy=sa['energy'],exact=z['optimalEnergy'])
print(out)
Path(__file__).with_name('case.json').write_text(json.dumps(out,indent=2,default=str))
