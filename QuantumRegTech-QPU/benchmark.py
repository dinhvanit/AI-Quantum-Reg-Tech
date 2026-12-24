"""Reproduce the four-period QAOA benchmark using the repository's weekly CSV."""

import csv
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ["MARKET_DATABASE_URL"] = ""
os.environ["MARKET_PRICE_WEEKLY_PATH"] = str(ROOT / "data/market_prices_weekly.csv")
os.environ["GENERATED_DATA_DIR"] = str(ROOT / "data/generated")
from app.services import portfolio_optimizer as po, qubo_solver as qs  # noqa: E402

TICKERS = sorted("VNM SAB MCM DBC PAN QNS".split())
SEEDS = (11, 37, 79, 205, 2026)
K = 3


def benchmark():
    data = po.load_data_file("financial_engine.json")
    prices = po._load_prices()
    for year in data["periods"]:
        records = {r["ticker"]: r for r in data["records"] if r["dataYear"] == year}
        missing = set(TICKERS) - records.keys()
        if missing:
            print(f"Skipping {year}: missing {sorted(missing)}")
            continue
        dates = {records[t]["decisionDate"] for t in TICKERS}
        if len(dates) != 1:
            raise ValueError(f"Inconsistent decision dates in {year}")
        decision = dates.pop()
        cutoff = date.fromisoformat(decision) - timedelta(days=1)
        cov, _, variance, _, window = po._annualized_covariance(
            prices, TICKERS, year, cutoff
        )
        lam = float(data["params"]["market"][str(year)]["marketRiskPremium"]) / variance
        scores = []
        for ticker in TICKERS:
            record = records[ticker]["calculated"]
            scores.append(
                record["returns"]["capmExpected"]
                + 0.30 * record["esg"]["total"]
                - 0.25 * record["altman"]["rFinTotal"]
            )
        a = np.array(scores)
        order = qs.top_candidates(a, len(a))
        q, offset, _ = qs.build_qubo(a[order], cov[np.ix_(order, order)], lam, K)
        energy, bits, _ = qs.energy_spectrum(q, offset, len(a))
        feasible = energy[bits.sum(axis=1) == K]
        for seed in SEEDS:
            sa = qs.simulated_annealing(q, offset, K, seed=seed, steps=100, restarts=3)
            for layers in (1, 2):
                z = qs.qaoa_simulate(
                    q,
                    offset,
                    K,
                    mixer="xy",
                    layers=layers,
                    restarts=3,
                    maxiter=180,
                    seed=seed,
                    shots=2000,
                )
                yield dict(
                    year=year,
                    decision=decision,
                    last=window["windowEnd"],
                    seed=seed,
                    layers=layers,
                    order=" ".join(TICKERS[i] for i in order),
                    optimum=z["optimalEnergy"],
                    random=z["optimalCount"] / len(feasible),
                    p_opt=z["probabilityOptimal"],
                    p_valid=z["probabilityFeasible"],
                    gap=z["conditionalExpectedEnergy"] - feasible.min(),
                    random_gap=feasible.mean() - feasible.min(),
                    sa_hit=int(abs(sa["energy"] - feasible.min()) < 1e-10),
                )


if __name__ == "__main__":
    rows = list(benchmark())
    if not rows:
        raise SystemExit("No periods with all six tickers.")
    with Path(__file__).with_suffix(".csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} configurations")
