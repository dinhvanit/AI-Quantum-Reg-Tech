"""Quantum Inspire adapter for the existing six-qubit QAOA experiment."""
import argparse
import json
from pathlib import Path

import numpy as np
from qiskit import transpile
from qiskit.quantum_info import Statevector
from qiskit_quantuminspire import cqasm
from qiskit_quantuminspire.qi_jobs import QIJob
from qiskit_quantuminspire.qi_provider import QIProvider

from pilot import build, compile_pair, dump

LABELS = ("xy", "reverse_control")


def report(out, info, counts, metrics, ideal, n):
    dump(out / "counts.json", counts)
    data = {"run": info, "ideal": ideal}
    for label, histogram in zip(LABELS, counts, strict=True):
        total = sum(histogram.values())
        if total <= 0:
            raise ValueError("No measured samples")
        p = np.zeros(2**n)
        for bits, count in histogram.items():
            if len(bits) != n or set(bits) - {"0", "1"}:
                raise ValueError(f"Unexpected measurement {bits}")
            p[int(bits, 2)] = count / total
        data[label] = dict(metrics(p), shots_done=total)
        print(label, "P(opt) =", data[label]["optimal"], "P(K) =", data[label]["feasible"])
    dump(out / "report.json", data)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true")
    mode.add_argument("--submit", metavar="BACKEND")
    mode.add_argument("--resume", type=Path)
    parser.add_argument("--out", type=Path, default=Path("qi-export"))
    parser.add_argument("--shots", type=int, default=1024)
    args = parser.parse_args()
    if args.list:
        for backend in QIProvider().backends():
            spec = backend.get_backend_type()
            print(spec.name, "QPU" if spec.is_hardware else "SIM", spec.nqubits, spec.status, spec.max_number_of_shots)
        return
    out = args.resume or args.out
    case = json.loads(((out if args.resume else Path(__file__).parent) / "case.json").read_text())
    circuits, metrics, ideal = build(case)
    n = len(case["tickers"])
    if not args.submit and not args.resume:
        if (out / "job.json").exists():
            parser.error("Use a separate export directory")
        out.mkdir(parents=True, exist_ok=True)
        for label, circuit in zip(LABELS, circuits, strict=True):
            compiled = transpile(circuit, basis_gates=["rx", "ry", "rz", "cz"],
                                 optimization_level=2, seed_transpiler=205)
            if not Statevector(circuit.remove_final_measurements(inplace=False)).equiv(
                    Statevector(compiled.remove_final_measurements(inplace=False))):
                raise ValueError("Compilation changed the ideal state")
            (out / f"{label}.cq").write_text(cqasm.dumps(compiled))
        print("Offline export only:", out)
        return

    provider = QIProvider()
    if args.resume:
        info = json.loads((out / "job.json").read_text())
    else:
        backend = provider.get_backend(args.submit)
        spec = backend.get_backend_type()
        if not spec.is_hardware or spec.nqubits < n or not backend.available:
            parser.error("Select an available hardware backend with at least six qubits")
        if not 1 <= args.shots <= spec.max_number_of_shots:
            parser.error(f"Shots must be in 1..{spec.max_number_of_shots}")
        if out.exists():
            parser.error("Use a new --out directory, or --resume an existing run")
        pair, stats = compile_pair(circuits, backend)
        asm = [cqasm.dumps(c) for c in pair]
        print(backend.name, stats, "2 circuits,", args.shots, "shots each")
        if input("Check quota and costs. Type RUN to submit both: ") != "RUN":
            return
        out.mkdir(parents=True, exist_ok=False)
        dump(out / "case.json", case)
        info = dict(backend=backend.name, shots=args.shots, stats=stats, jobs=[])
        dump(out / "job.json", info)
        for label, circuit, text in zip(LABELS, pair, asm, strict=True):
            (out / f"{label}.cq").write_text(text)
            job = backend.run(circuit, shots=args.shots)
            print(label, "batch ID", job.batch_job_id, flush=True)
            job.serialize(out / f"{label}.qpy")
            info["jobs"].append(dict(label=label, batch_id=job.batch_job_id))
            dump(out / "job.json", info)

    counts = []
    for item in info["jobs"]:
        job = QIJob.deserialize(provider, out / (item["label"] + ".qpy"))
        result = job.result(timeout=600)
        if not result.success:
            raise RuntimeError(result.system_messages)
        counts.append(dict(result.get_counts(0)))
        dump(out / (item["label"] + ".json"), counts[-1])
    if len(counts) != 2:
        parser.error("Incomplete submission. Check My QI before submitting anything else.")
    report(out, info, counts, metrics, ideal, n)


if __name__ == "__main__":
    main()
