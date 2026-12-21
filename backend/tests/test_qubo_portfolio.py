import numpy as np
import pytest
from fastapi import HTTPException

from app.repositories.workbook import load_data_file
from app.services.portfolio_optimizer import optimize_portfolio
from app.services.qubo_solver import (
    build_qubo,
    exact_qubo,
    qaoa_simulate,
    qubo_energy,
    simulated_annealing,
    solve_qubo,
)


def _problem(n=9, k=3, seed=7):
    rng = np.random.default_rng(seed)
    a = rng.normal(0.08, 0.05, n)
    factor = rng.normal(0, 0.02, (n, n))
    sigma = factor @ factor.T + np.eye(n) * 0.01
    lam = 2.0
    q, const, penalty = build_qubo(a, sigma, lam, k)
    return a, sigma, lam, k, q, const, penalty


def test_qubo_matrix_energy_matches_objective():
    a, sigma, lam, k, q, const, penalty = _problem(n=6, k=3, seed=3)
    rng = np.random.default_rng(11)
    for _ in range(30):
        x = rng.integers(0, 2, size=6).astype(float)
        expected = (
            -(a @ x) / k
            + (lam / (2 * k**2)) * float(x @ sigma @ x)
            + penalty * float(x.sum() - k) ** 2
        )
        assert qubo_energy(q, const, x) == pytest.approx(expected, abs=1e-10)


def test_exact_sa_and_qaoa_agree_on_small_problem():
    a, sigma, lam, k, q, const, _ = _problem(n=9, k=3, seed=5)
    exact = exact_qubo(q, const, k)
    annealed = simulated_annealing(q, const, k, seed=2026, steps=8000, restarts=4)
    assert annealed["energy"] == pytest.approx(exact["optimalEnergy"], abs=1e-9)

    solved = solve_qubo(a, sigma, lam, k, solver="sa", seed=2026, sa_steps=8000, sa_restarts=4)
    assert solved["solverUsed"] == "sa"
    assert solved["matchesOptimal"] is True
    assert solved["optimalEnergy"] == pytest.approx(exact["optimalEnergy"], abs=1e-9)


def test_qaoa_xy_keeps_cardinality_constraint():
    a, sigma, lam, k, q, const, _ = _problem(n=6, k=3, seed=9)
    result = qaoa_simulate(q, const, k, mixer="xy", layers=2, restarts=2, maxiter=140, shots=400, seed=2026)
    assert result["probabilityFeasible"] == pytest.approx(1.0, abs=1e-9)
    assert result["sampleFeasible"] is True
    assert int(result["x"].sum()) == k
    assert result["probabilityOptimal"] >= result["uniformProbabilityOptimal"] - 1e-12
    assert result["optimalEnergy"] == pytest.approx(exact_qubo(q, const, k)["optimalEnergy"])


def test_qaoa_standard_reports_feasibility_probability():
    a, sigma, lam, k, q, const, _ = _problem(n=5, k=3, seed=13)
    result = qaoa_simulate(q, const, k, mixer="standard", layers=1, restarts=1, maxiter=80, shots=300, seed=2026)
    assert 0.0 < result["probabilityFeasible"] <= 1.0
    assert int(result["x"].sum()) == k
    assert result["optimalEnergy"] == pytest.approx(exact_qubo(q, const, k)["optimalEnergy"])


def test_optimize_portfolio_qubo_exact_matches_cardinality_and_weights():
    tickers = ["VNM", "MCH", "MCM", "SBT", "QNS"]
    result = optimize_portfolio(
        2024,
        tickers,
        0.3,
        0.25,
        method="qubo",
        qubo={"solver": "exact", "cardinality": 3, "candidate_limit": 5},
    )
    assert result["method"] == "qubo"
    qubo = result["qubo"]
    assert qubo["solverUsed"] == "exact"
    assert qubo["cardinality"] == 3
    assert len(qubo["selectedTickers"]) == 3
    assert qubo["matchesOptimal"] is True
    assert result["weights"].keys() == set(tickers)
    selected = [ticker for ticker, weight in result["weights"].items() if weight > 0]
    assert sorted(selected) == sorted(qubo["selectedTickers"])
    for ticker in selected:
        assert result["weights"][ticker] == pytest.approx(1 / 3)
    assert sum(result["weights"].values()) == pytest.approx(1.0)
    assert result["metrics"]["annualizedVolatility"] > 0


def test_optimize_portfolio_qubo_qaoa_returns_simulation_stats():
    tickers = ["VNM", "MCH", "MCM", "SBT", "QNS"]
    result = optimize_portfolio(
        2024,
        tickers,
        0.3,
        0.25,
        method="qubo",
        qubo={
            "solver": "qaoa",
            "cardinality": 3,
            "candidate_limit": 5,
            "layers": 1,
            "restarts": 1,
            "maxiter": 80,
            "shots": 300,
            "seed": 2026,
        },
    )
    qubo = result["qubo"]
    assert qubo["solverUsed"] == "qaoa"
    assert qubo["qaoa"]["probabilityFeasible"] == pytest.approx(1.0)
    assert len(qubo["selectedTickers"]) == 3
    assert any("mô phỏng" in warning.lower() for warning in result["warnings"])


def test_optimize_portfolio_qubo_rejects_invalid_cardinality():
    tickers = ["VNM", "MCH", "MCM", "SBT", "QNS"]
    with pytest.raises(HTTPException) as error:
        optimize_portfolio(2024, tickers, 0.3, 0.25, method="qubo", qubo={"cardinality": 2})
    assert error.value.status_code == 422
    with pytest.raises(HTTPException) as error:
        optimize_portfolio(2024, tickers, 0.3, 0.25, method="qubo", qubo={"cardinality": 4, "candidate_limit": 3})
    assert error.value.status_code == 422


def test_optimize_portfolio_qubo_hybrid_uses_slsqp_with_bounds():
    tickers = ["VNM", "MCH", "MCM", "SBT", "QNS"]
    result = optimize_portfolio(
        2024,
        tickers,
        0.3,
        0.25,
        method="qubo",
        qubo={"mode": "hybrid", "solver": "exact", "cardinality": 3, "candidate_limit": 5, "min_weight": 0.05},
    )
    qubo = result["qubo"]
    assert qubo["mode"] == "hybrid"
    assert qubo["weightMethod"] == "slsqp_markowitz"
    assert qubo["minWeight"] == pytest.approx(0.05)
    assert len(qubo["selectedTickers"]) == 3
    selected = {ticker: result["weights"][ticker] for ticker in qubo["selectedTickers"]}
    assert sum(selected.values()) == pytest.approx(1.0)
    for ticker, weight in selected.items():
        assert 0.05 - 1e-9 <= weight <= 0.40 + 1e-9
    assert any(abs(weight - 1 / 3) > 1e-4 for weight in selected.values())
    assert result["weights"].keys() == set(tickers)
    assert all(result["weights"][ticker] == pytest.approx(0.0) for ticker in tickers if ticker not in selected)
    assert "equalWeightMetrics" in qubo


def test_optimize_portfolio_qubo_hybrid_scans_full_universe_with_sa():
    engine = load_data_file("financial_engine.json")
    tickers = sorted({record["ticker"] for record in engine["records"] if record["dataYear"] == 2026})
    assert len(tickers) >= 100
    result = optimize_portfolio(
        2026,
        tickers,
        0.3,
        0.25,
        method="qubo",
        qubo={
            "mode": "hybrid",
            "solver": "auto",
            "cardinality": 5,
            "candidate_limit": len(tickers),
            "min_weight": 0.02,
            "sa_steps": 2000,
            "sa_restarts": 1,
        },
    )
    qubo = result["qubo"]
    assert qubo["solverUsed"] == "sa"
    assert qubo["candidateLimit"] == len(tickers)
    assert len(qubo["candidateTickers"]) == len(tickers)
    assert any("Toàn bộ mã" in caveat for caveat in qubo["caveats"])
    assert len(qubo["selectedTickers"]) == 5
    assert sum(result["weights"].values()) == pytest.approx(1.0)
    assert all(0.02 - 1e-9 <= weight <= 0.40 + 1e-9 for weight in result["weights"].values() if weight > 0)


def test_optimize_portfolio_qubo_hybrid_rejects_infeasible_min_weight():
    tickers = ["VNM", "MCH", "MCM", "SBT", "QNS"]
    with pytest.raises(HTTPException) as error:
        optimize_portfolio(
            2024,
            tickers,
            0.3,
            0.25,
            method="qubo",
            qubo={"mode": "hybrid", "cardinality": 3, "candidate_limit": 5, "min_weight": 0.4},
        )
    assert error.value.status_code == 422
