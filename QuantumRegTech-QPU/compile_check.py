"""Offline compile only, never submits."""
import json
from qiskit_ibm_runtime.fake_provider import FakeSherbrooke
from qiskit.circuit.library import RYGate
from qiskit import QuantumCircuit,transpile
import pilot as p

def generic(n,k):
    qc=QuantumCircuit(n)
    qc.x(range(n-k,n))
    for m in range(n,1,-1):
        for j in range(1,min(k,m-1)+1):
            i=m-j-1
            qc.cx(i,m-1)
            controls=[m-1] if j==1 else [m-1,i+1]
            qc.append(RYGate(2*p.math.acos(p.math.sqrt(j/m))).control(len(controls)),controls+[i])
            qc.cx(i,m-1)
    return qc

if __name__=='__main__':
    d=json.loads(p.Path('case.json').read_text())
    backend=FakeSherbrooke()
    circuits,_,_=p.build(d)
    _,stats=p.compile_pair(circuits,backend)
    p.dicke=generic
    base,_,_=p.build(d)
    for a,b in zip(circuits,base):
        assert p.Statevector(a.remove_final_measurements(inplace=False)).equiv(p.Statevector(b.remove_final_measurements(inplace=False)))
    stats['generic_205']=[dict(depth=c.depth(),two_qubit=c.num_nonlocal_gates()) for c in transpile(base,backend=backend,optimization_level=3,seed_transpiler=205,num_processes=1)]
    print(stats)
    p.dump('fake_compile.json',stats)
