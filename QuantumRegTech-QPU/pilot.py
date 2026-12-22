"""QuantumRegTech. Offline unless --submit or --resume is specified."""
import argparse,json,math,getpass,os
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from qiskit import QuantumCircuit,transpile,qpy
from qiskit.quantum_info import Statevector
from qiskit.primitives import StatevectorSampler

def dump(file,data):
    Path(file).write_text(json.dumps(data,indent=2,allow_nan=False))

def dicke(n,k):
    # Recursively split unary weights between the last bit and the prefix.
    qc=QuantumCircuit(n)
    qc.x(range(n-k,n))
    for m in range(n,1,-1):
        for j in range(1,min(k,m-1)+1):
            i=m-j-1
            qc.cx(i,m-1)
            theta=2*math.acos(math.sqrt(j/m))
            if j==1:
                qc.cry(theta,m-1,i)
            else:
                # Uniformly controlled Ry, only rotate on 11, using a Gray-code cycle.
                for sign,control in [(1,m-1),(-1,i+1)]*2:
                    qc.ry(sign*theta/4,i)
                    qc.cx(control,i)
            qc.cx(i,m-1)
    return qc

def build(d):
    names=d['tickers']; n=len(names); k=d['k']
    a=np.array(d['scores']); sig=np.array(d['cov']); lam=d['lam']
    q=lam*sig/(2*k*k)-np.diag(a/k)
    bits=(np.arange(2**n)[:,None]>>np.arange(n))&1
    valid=bits.sum(1)==k
    E=np.einsum('bi,ij,bj->b',bits,q,bits)
    opt=valid & (abs(E-E[valid].min())<1e-12)
    assert abs(E[opt][0]-d['exact'])<1e-9
    start=dicke(n,k)
    np.testing.assert_allclose(Statevector(start).data,valid/math.sqrt(valid.sum()),atol=1e-9)
    # Keep the same interactions in the control, but scramble which ticker receives each phase.
    def circuit(order):
        g,b=d['angles']; h=q[np.ix_(order,order)]*g/E[valid].std()
        qc=start.copy()
        for i in range(n):
            qc.rz(-h[i].sum(),i)
            for j in range(i):
                qc.rzz(h[i,j],i,j)
        for parity in [0,1]:
            for i in range(parity,n,2):
                qc.rxx(b,i,(i+1)%n); qc.ryy(b,i,(i+1)%n)
        return qc
    circuits=[circuit(list(range(n))),circuit(list(reversed(range(n))))]
    def metrics(p):
        f=p[valid].sum()
        r=dict(feasible=float(f),optimal=float(p[opt].sum()))
        support=np.flatnonzero((p>0)&valid)
        if not len(support): return r
        pool=support[np.argsort(E[support])[:3]]
        proposals=[]
        for best in pool:
            idx=np.flatnonzero(bits[best])
            u=a[idx]; s=sig[np.ix_(idx,idx)]
            res=minimize(lambda w:lam/2*w@s@w-u@w,np.ones(k)/k,method='SLSQP',
                         bounds=[(.02,.40)]*k,constraints={'type':'eq','fun':lambda w:w.sum()-1},
                         options={'ftol':1e-12})
            if not res.success: raise RuntimeError(res.message)
            proposals.append(dict(bits=format(best,f'0{n}b'),energy=float(res.fun),
                                  weights=dict(zip([names[i] for i in idx],res.x.tolist()))))
        best=int(pool[0])
        return dict(**r,conditional=float(p[opt].sum()/f),mean_gap=float(p[valid]@(E[valid]-E[opt][0])/f),
                    best=format(best,f'0{n}b'),weights=proposals[0]['weights'],
                    shortlist=proposals,reranked=min(proposals,key=lambda x:x['energy']))
    ideal=[metrics(Statevector(c).probabilities()) for c in circuits]
    assert abs(ideal[0]['optimal']-d['p_cpu'])<1e-8
    print('Ideal',ideal,'uniform feasible baseline',opt.sum()/valid.sum())
    for c in circuits: c.measure_all()
    return circuits,metrics,ideal

def compile_pair(circuits,backend):
    attempts=[]
    for seed in [205,11,37,79,101,157,251,307]:
        pair=transpile(circuits,backend=backend,optimization_level=3,seed_transpiler=seed,num_processes=1)
        stats=[dict(depth=c.depth(),two_qubit=c.num_nonlocal_gates()) for c in pair]
        attempts.append((sum(x['two_qubit'] for x in stats),max(x['depth'] for x in stats),seed,pair,stats))
    _,_,seed,pair,stats=min(attempts,key=lambda item:item[:3])
    return pair,dict(seed=seed,selected=stats,reference_205=attempts[0][-1])

def main():
    ap=argparse.ArgumentParser()
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument('--submit',action='store_true')
    mode.add_argument('--resume',type=Path)
    ap.add_argument('--out',type=Path,default=Path('offline'))
    ap.add_argument('--shots',type=int,default=1024)
    args=ap.parse_args()
    out=args.resume or args.out
    if args.submit: out.mkdir(parents=True,exist_ok=False)
    elif not args.resume: out.mkdir(parents=True,exist_ok=True)
    elif not out.is_dir(): ap.error('Missing run directory')
    if not args.submit and not args.resume and (out/'job.json').exists(): ap.error('Use another output directory')
    d=json.loads(((out if args.resume else Path(__file__).parent)/'case.json').read_text())
    circuits,metrics,ideal=build(d)
    if not args.resume: dump(out/'case.json',d)
    if args.submit or args.resume:
        from qiskit_ibm_runtime import QiskitRuntimeService,SamplerV2
        service=QiskitRuntimeService(channel='ibm_quantum_platform',instance=os.environ['IBM_CRN'],token=getpass.getpass('IBM Cloud API key: '))
        if args.resume:
            info=json.loads((out/'job.json').read_text())
            job=service.job(info['job_id'])
        else:
            backend=service.least_busy(operational=True,simulator=False,min_num_qubits=len(d['tickers']))
            isa,stats=compile_pair(circuits,backend)
            print(backend.name,stats,'shots per circuit',args.shots)
            if input('Check plan and costs. Type RUN to submit: ')!='RUN': return
            with open(out/'isa.qpy','wb') as f: qpy.dump(isa,f)
            job=SamplerV2(mode=backend).run(isa,shots=args.shots)
            info=dict(job_id=job.job_id(),backend=backend.name,stats=stats,shots=args.shots)
            dump(out/'job.json',info)
        print(info,flush=True)
    else:
        info=dict(backend='StatevectorSampler CPU',shots=args.shots)
        job=StatevectorSampler(seed=205).run(circuits,shots=args.shots)
    counts=[r.data.meas.get_counts() for r in job.result()]
    dump(out/'counts.json',counts)
    assert len(counts)==2
    report=dict(run=info,ideal=ideal)
    for label,h in zip(['xy','reverse_control'],counts):
        p=np.zeros(2**len(d['tickers']))
        for word,count in h.items(): p[int(word,2)]=count/sum(h.values())
        report[label]=metrics(p)
    dump(out/'report.json',report)
    print(report)
if __name__=='__main__': main()
