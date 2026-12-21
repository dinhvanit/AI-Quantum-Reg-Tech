from __future__ import annotations

import csv
import logging
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import minimize
from fastapi import HTTPException

from app.core.config import ROOT
from app.repositories import market_data
from app.repositories.workbook import load_data_file
from app.services.qubo_solver import (
    DEFAULT_CANDIDATE_LIMIT,
    DEFAULT_QAOA_LAYERS,
    DEFAULT_QAOA_MAXITER,
    DEFAULT_QAOA_RESTARTS,
    DEFAULT_SA_RESTARTS,
    DEFAULT_SA_STEPS,
    DEFAULT_SEED,
    DEFAULT_SHOTS,
    EXACT_MAX_QUBITS,
    QAOA_MAX_QUBITS,
    default_cardinality,
    top_candidates,
    solve_qubo,
)


logger = logging.getLogger(__name__)

# Covariance dùng lợi suất TUẦN trong 24 tháng (khoảng 104 quan sát), cùng dữ liệu và cửa sổ với beta.
# Với 30 mã, giá tháng 36 tháng chỉ có 36 quan sát nên ma trận gần suy biến (số điều kiện ~3.000);
# giá tuần 24 tháng cho số điều kiện ~100, sau đó co rút Ledoit-Wolf để ổn định thêm.
PRICE_PATH = Path(os.getenv("MARKET_PRICE_WEEKLY_PATH") or ROOT / "data" / "market_prices_weekly.csv")
WINDOW_MONTHS = 24
PERIODS_PER_YEAR = 52
MIN_OBSERVATIONS = 48  # ~11 tháng, tương đương ngưỡng 11 tháng của bản giá tháng trước đây
WEIGHT_MIN = 0.0  # sàn 0% như backtest/kiểm định ngoài mẫu (đội chốt 13/12/2026); trần 40% mỗi mã
WEIGHT_MAX = 0.40


def _load_prices() -> list[dict[str, Any]]:
    if market_data.enabled():
        try:
            rows = market_data.load_price_rows("weekly")
            if rows:
                return rows
        except Exception:
            logger.exception("Could not read weekly prices from market DB; falling back to CSV")
    if not PRICE_PATH.exists():
        raise HTTPException(status_code=503, detail="Thiếu chuỗi giá tuần trong DB hoặc file dùng cho bộ đề xuất Markowitz + ESG.")
    try:
        with PRICE_PATH.open(encoding="utf-8-sig", newline="") as source:
            rows = []
            for row in csv.DictReader(source):
                values: dict[str, Any] = {"date": date.fromisoformat(row["date"])}
                for ticker, raw in row.items():
                    if ticker == "date" or ticker is None:
                        continue
                    value = (raw or "").strip()
                    values[ticker.strip().upper()] = float(value) if value else None
                rows.append(values)
            return sorted(rows, key=lambda row: row["date"])
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(status_code=503, detail="Không đọc được chuỗi giá tuần của bộ đề xuất.") from exc


def _ledoit_wolf(returns: np.ndarray) -> tuple[np.ndarray, float]:
    """Ledoit & Wolf (2004): co rút hiệp phương sai mẫu về đích μ·I.

    `returns` là ma trận n quan sát x p mã. Trả về (ma trận đã co rút, hệ số co rút trong [0, 1]).
    Cùng công thức với sklearn.covariance.LedoitWolf để không phải thêm thư viện.
    """
    n, p = returns.shape
    centered = returns - returns.mean(axis=0)
    sample = centered.T @ centered / n
    target_scale = float(np.trace(sample)) / p
    distance = float(((sample - target_scale * np.eye(p)) ** 2).sum()) / p
    if distance == 0:
        return sample, 0.0
    squared = centered**2
    dispersion = float((squared.T @ squared).sum() / n - (sample**2).sum()) / (p * n)
    shrinkage = min(dispersion, distance) / distance
    return (1 - shrinkage) * sample + shrinkage * target_scale * np.eye(p), shrinkage


def _window_cutoff(data_year: int, cutoff: date | None) -> date:
    """Ngày cuối của cửa sổ giá: phiên trước ngày ra quyết định; mặc định 31/12 năm dữ liệu (dữ liệu cũ)."""
    return cutoff or date(data_year, 12, 31)


def _price_window(rows: list[dict[str, Any]], data_year: int, cutoff: date | None = None) -> list[dict[str, Any]]:
    """Các phiên giá trong WINDOW_MONTHS tháng tính đến ngày cuối cửa sổ, kèm một phiên làm mốc đầu kỳ."""
    cutoff = _window_cutoff(data_year, cutoff)
    start = cutoff.replace(year=cutoff.year - WINDOW_MONTHS // 12)
    upto = [row for row in rows if row["date"] <= cutoff]
    first = next((i for i, row in enumerate(upto) if row["date"] > start), len(upto))
    return upto[max(first - 1, 0):]


def _annualized_covariance(rows: list[dict[str, Any]], tickers: list[str], data_year: int, cutoff: date | None = None) -> tuple[np.ndarray, np.ndarray, float, list[dict[str, int]], dict[str, Any]]:
    cutoff = _window_cutoff(data_year, cutoff)
    prices = _price_window(rows, data_year, cutoff)
    if len(prices) < MIN_OBSERVATIONS + 1:
        raise HTTPException(status_code=422, detail=f"Không đủ chuỗi giá tuần trước {cutoff.isoformat()} để tính covariance.")

    returns: list[dict[str, Any]] = []
    for previous, current in zip(prices, prices[1:]):
        item: dict[str, Any] = {"date": current["date"]}
        for ticker in [*tickers, "VNINDEX"]:
            start, end = previous.get(ticker), current.get(ticker)
            item[ticker] = end / start - 1 if start not in (None, 0) and end is not None else None
        returns.append(item)

    counts = [{"ticker": ticker, "observations": sum(row[ticker] is not None for row in returns)} for ticker in tickers]
    insufficient = [item for item in counts if item["observations"] < MIN_OBSERVATIONS]
    if insufficient:
        detail = ", ".join(f"{item['ticker']} ({item['observations']})" for item in insufficient)
        raise HTTPException(status_code=422, detail=f"Thiếu tối thiểu {MIN_OBSERVATIONS} tuần lợi suất cho: {detail}.")

    # Ledoit-Wolf cần một ma trận quan sát đầy đủ: chỉ giữ các tuần mà mọi mã đã chọn đều có giá.
    common = [row for row in returns if all(row[ticker] is not None for ticker in tickers)]
    if len(common) < MIN_OBSERVATIONS:
        raise HTTPException(status_code=422, detail=f"Chỉ có {len(common)} tuần chung cho các mã đã chọn; cần tối thiểu {MIN_OBSERVATIONS}.")
    matrix = np.asarray([[row[ticker] for ticker in tickers] for row in common], dtype=float)
    shrunk, shrinkage = _ledoit_wolf(matrix)
    covariance = shrunk * PERIODS_PER_YEAR

    market_returns = np.asarray([row["VNINDEX"] for row in returns if row["VNINDEX"] is not None], dtype=float)
    if len(market_returns) < MIN_OBSERVATIONS:
        raise HTTPException(status_code=422, detail="Không đủ dữ liệu VN-Index để tính hệ số ngại rủi ro λ.")
    market_variance = float(np.var(market_returns, ddof=1) * PERIODS_PER_YEAR)
    info = {
        "windowStart": prices[0]["date"].isoformat(),
        "windowEnd": prices[-1]["date"].isoformat(),
        "commonObservations": len(common),
        "shrinkage": shrinkage,
    }
    return covariance, market_returns, market_variance, counts, info


def _solve(
    mu: np.ndarray,
    sigma: np.ndarray,
    lam: float,
    lower_bound: float = WEIGHT_MIN,
    upper_bound: float = WEIGHT_MAX,
) -> np.ndarray:
    n = len(mu)
    if n == 0 or n * lower_bound > 1.0 + 1e-12 or n * upper_bound < 1.0 - 1e-12:
        raise HTTPException(
            status_code=422,
            detail=f"Không thể phân bổ {n} mã với sàn {lower_bound:.2%} và trần {upper_bound:.2%}.",
        )

    def objective(weights: np.ndarray) -> float:
        return float(-(weights @ mu - 0.5 * lam * weights @ sigma @ weights))

    def gradient(weights: np.ndarray) -> np.ndarray:
        return -(mu - lam * sigma @ weights)

    result = minimize(
        objective,
        np.full(n, 1 / n),
        jac=gradient,
        method="SLSQP",
        bounds=[(lower_bound, upper_bound)] * n,
        constraints=[{"type": "eq", "fun": lambda weights: float(weights.sum() - 1), "jac": lambda weights: np.ones(n)}],
        options={"ftol": 1e-12, "maxiter": 500},
    )
    if not result.success:
        raise HTTPException(status_code=422, detail=f"Không tìm được phân bổ khả thi: {result.message}")
    return np.asarray(result.x, dtype=float)


def _portfolio_metrics(weights: np.ndarray, records: list[dict[str, Any]], sigma: np.ndarray) -> dict[str, float | None]:
    mu = np.asarray([record["calculated"]["returns"]["capmExpected"] for record in records], dtype=float)
    realized_values = [record["calculated"]["returns"]["adjustedPricePeriod"] for record in records]
    esg = np.asarray([record["calculated"]["esg"]["total"] for record in records], dtype=float)
    risk = np.asarray([record["calculated"]["altman"]["rFinTotal"] for record in records], dtype=float)
    return {
        "expectedReturn": float(weights @ mu),
        "historicalReturn": float(weights @ np.asarray(realized_values, dtype=float)) if all(value is not None for value in realized_values) else None,
        "esgScore": float(weights @ esg),
        "rFinTotal": float(weights @ risk),
        "annualizedVolatility": float(np.sqrt(max(weights @ sigma @ weights, 0))),
    }


def _price_validation_warnings(price_rows: list[dict[str, Any]], records: list[dict[str, Any]]) -> list[str]:
    warnings = []
    for record in records:
        ticker = record["ticker"]
        forecast_year = record["forecastYear"]
        holding = record.get("holdingPeriod") or {}
        if holding.get("start"):
            # Kỳ nắm giữ từ ngày quyết định: so giá tuần tại phiên đầu và phiên cuối của kỳ.
            if not holding.get("end"):
                continue
            start, end = date.fromisoformat(holding["start"]), date.fromisoformat(holding["end"])
            previous = [row for row in price_rows if row["date"] <= start and row.get(ticker) is not None]
            current = [row for row in price_rows if row["date"] <= end and row.get(ticker) is not None]
        else:
            previous = [row for row in price_rows if row["date"].year == forecast_year - 1 and row.get(ticker) is not None]
            current = [row for row in price_rows if row["date"].year == forecast_year and row.get(ticker) is not None]
        if not previous or not current:
            warnings.append(f"Thiếu giá để đối chiếu lợi suất lịch sử {forecast_year} của {ticker}.")
            continue
        price_return = current[-1][ticker] / previous[-1][ticker] - 1
        sheet_return = record["calculated"]["returns"]["adjustedPricePeriod"]
        if sheet_return is None:
            continue
        difference = price_return - sheet_return
        if abs(difference) > 0.05:
            warnings.append(f"{ticker} ({forecast_year}): lợi suất tính từ chuỗi giá lệch {difference * 100:+.2f} điểm % so với dữ liệu nguồn.")
    return warnings


def _qubo_portfolio(
    tickers: list[str],
    scores: np.ndarray,
    covariance: np.ndarray,
    lam: float,
    options: dict[str, Any] | None,
) -> tuple[np.ndarray, dict[str, Any], list[str]]:
    """Chọn đúng K mã bằng QUBO; mode='hybrid' chạy thêm SLSQP trên đúng K mã đó."""
    options = options or {}
    mode = str(options.get("mode") or "equal").lower()
    if mode not in ("equal", "hybrid"):
        raise HTTPException(status_code=422, detail="mode phải là 'equal' hoặc 'hybrid'.")
    solver = str(options.get("solver") or "auto").lower()
    if solver not in ("auto", "exact", "sa", "qaoa"):
        raise HTTPException(status_code=422, detail="solver phải là 'auto', 'exact', 'sa' hoặc 'qaoa'.")
    try:
        candidate_limit = int(options.get("candidate_limit") or DEFAULT_CANDIDATE_LIMIT)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="candidate_limit không hợp lệ.") from exc
    if candidate_limit < 3:
        raise HTTPException(status_code=422, detail="Cần ít nhất 3 mã ứng viên cho QUBO (tỷ trọng đều và trần 40%).")
    resolved_solver = solver
    requested_candidate_count = min(candidate_limit, len(tickers))
    candidate_count = requested_candidate_count
    solver_cap = None
    if resolved_solver == "exact" and candidate_count > EXACT_MAX_QUBITS:
        candidate_count = EXACT_MAX_QUBITS
        solver_cap = "exact"
    if resolved_solver == "qaoa" and candidate_count > QAOA_MAX_QUBITS:
        candidate_count = QAOA_MAX_QUBITS
        solver_cap = "qaoa"
    candidate_indices = top_candidates(scores, candidate_count)
    candidate_tickers = [tickers[i] for i in candidate_indices]
    cardinality = options.get("cardinality")
    if cardinality is None:
        cardinality = default_cardinality(candidate_count)
    try:
        cardinality = int(cardinality)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Số mã K cần chọn không hợp lệ.") from exc
    if cardinality < 3:
        raise HTTPException(status_code=422, detail="QUBO cần chọn K ≥ 3 mã để mỗi mã không vượt trần 40%.")
    if cardinality > candidate_count:
        raise HTTPException(
            status_code=422,
            detail=f"Số mã K={cardinality} vượt quá số ứng viên QUBO ({candidate_count}); tăng candidate_limit hoặc giảm K.",
        )
    try:
        min_weight = float(options.get("min_weight", 0.02)) if mode == "hybrid" else 0.0
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="min_weight không hợp lệ.") from exc
    if min_weight < 0 or min_weight > WEIGHT_MAX:
        raise HTTPException(status_code=422, detail="min_weight phải nằm trong [0, 40%].")
    if mode == "hybrid" and cardinality * min_weight > 1.0 + 1e-12:
        raise HTTPException(status_code=422, detail=f"K={cardinality} với sàn min_weight={min_weight:.2%} vượt quá 100% vốn.")

    a = scores[candidate_indices]
    sigma = covariance[np.ix_(candidate_indices, candidate_indices)]
    seed = int(options.get("seed", DEFAULT_SEED))
    penalty = options.get("penalty")
    try:
        result = solve_qubo(
            a,
            sigma,
            lam,
            cardinality,
            solver=resolved_solver,
            penalty=float(penalty) if penalty is not None else None,
            seed=seed,
            sa_steps=int(options.get("sa_steps", DEFAULT_SA_STEPS)),
            sa_restarts=int(options.get("sa_restarts", DEFAULT_SA_RESTARTS)),
            qaoa_layers=int(options.get("layers", DEFAULT_QAOA_LAYERS)),
            qaoa_restarts=int(options.get("restarts", DEFAULT_QAOA_RESTARTS)),
            qaoa_maxiter=int(options.get("maxiter", DEFAULT_QAOA_MAXITER)),
            qaoa_mixer=str(options.get("mixer") or "xy"),
            shots=int(options.get("shots", DEFAULT_SHOTS)),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    selected_local = np.flatnonzero(result["x"] > 0.5)
    if len(selected_local) != cardinality:
        raise HTTPException(status_code=422, detail="Bộ giải QUBO không trả về đúng K mã.")
    selected_global = [int(candidate_indices[i]) for i in selected_local]
    weights = np.zeros(len(tickers), dtype=float)
    weight_method = "equal"
    if mode == "equal":
        weights[selected_global] = 1.0 / cardinality
    else:
        support = np.asarray(selected_global, dtype=int)
        support_weights = _solve(
            scores[support],
            covariance[np.ix_(support, support)],
            lam,
            lower_bound=min_weight,
            upper_bound=WEIGHT_MAX,
        )
        weights[support] = support_weights
        weight_method = "slsqp_markowitz"

    optimal_x = result.get("optimalX")
    optimal_tickers = None
    if optimal_x is not None:
        optimal_local = np.flatnonzero(np.asarray(optimal_x) > 0.5)
        optimal_tickers = [candidate_tickers[int(i)] for i in optimal_local]

    solver_used = result.get("solverUsed", resolved_solver)
    qaoa_stats = None
    if solver_used == "qaoa":
        qaoa_stats = {
            "mixer": result.get("mixer"),
            "layers": result.get("layers"),
            "restarts": result.get("restarts"),
            "maxiter": result.get("maxiter"),
            "shots": result.get("shots"),
            "probabilityOptimal": result.get("probabilityOptimal"),
            "probabilityFeasible": result.get("probabilityFeasible"),
            "uniformProbabilityOptimal": result.get("uniformProbabilityOptimal"),
            "uniformProbabilityFeasible": result.get("uniformProbabilityFeasible"),
            "conditionalOptimalProbability": result.get("conditionalOptimalProbability"),
            "conditionalExpectedEnergy": result.get("conditionalExpectedEnergy"),
            "approximationRatio": result.get("approximationRatio"),
            "parameters": result.get("parameters"),
            "sampleFeasible": result.get("sampleFeasible"),
        }
    sa_stats = None
    if solver_used == "sa":
        sa_stats = {
            "steps": result.get("steps"),
            "restarts": result.get("restarts"),
        }

    matrix = result["matrix"]
    if mode == "equal":
        first_caveat = "QUBO chọn đúng K mã với tỷ trọng đều 1/K (mỗi mã 1/K ≤ 40% khi K ≥ 3); khác với Markowitz SLSQP cho tỷ trọng liên tục."
    else:
        first_caveat = (
            f"Hybrid: QUBO chọn tập {cardinality} mã (support) theo mô hình xấp xỉ tỷ trọng đều; "
            f"SLSQP tối ưu lại tỷ trọng liên tục trên đúng {cardinality} mã với sàn {min_weight:.2%} và trần 40%."
        )
    details: dict[str, Any] = {
        "mode": mode,
        "weightMethod": weight_method,
        "minWeight": min_weight,
        "cardinality": cardinality,
        "candidateLimit": candidate_limit,
        "candidateTickers": candidate_tickers,
        "selectedTickers": [tickers[i] for i in selected_global],
        "solverRequested": result.get("solverRequested", solver),
        "solverUsed": solver_used,
        "penalty": result.get("penalty"),
        "constant": result.get("const"),
        "energy": result.get("energy"),
        "optimalEnergy": result.get("optimalEnergy"),
        "optimalTickers": optimal_tickers,
        "optimalCount": result.get("optimalCount"),
        "matchesOptimal": result.get("matchesOptimal"),
        "approximationRatio": result.get("approximationRatio"),
        "elapsedMs": result.get("elapsedMs"),
        "seed": seed,
        "matrix": [[round(float(value), 8) for value in row] for row in matrix],
        "qaoa": qaoa_stats,
        "sa": sa_stats,
        "caveats": [
            first_caveat,
            f"Bước lọc ứng viên là cổ điển: lấy {candidate_count}/{len(tickers)} mã có điểm a_i = μ + γ·ESG − δ·R_fin cao nhất trước khi giải QUBO."
            if candidate_count < len(tickers)
            else "Toàn bộ mã đã chọn được đưa trực tiếp vào QUBO (không lọc ứng viên).",
            "Kết quả là mô phỏng trên CPU (vét cạn / simulated annealing / vector trạng thái numpy), không chạy trên phần cứng lượng tử thật và không tuyên bố quantum advantage.",
        ],
    }
    if solver_cap == "qaoa":
        details["caveats"].append(f"QAOA mô phỏng giới hạn {QAOA_MAX_QUBITS} qubit; đã tự lấy top {QAOA_MAX_QUBITS}/{requested_candidate_count} ứng viên. Dùng SA/auto để quét toàn bộ.")
    elif solver_cap == "exact":
        details["caveats"].append(f"Vét cạn giới hạn {EXACT_MAX_QUBITS} ứng viên; đã tự lấy top {EXACT_MAX_QUBITS}/{requested_candidate_count} ứng viên.")
    if qaoa_stats is not None:
        details["caveats"].append(
            "QAOA mixer='xy' giữ ràng buộc đúng K mã bằng trạng thái đầu Dicke và mixer XY trên vòng; mixer='standard' dùng |+⟩^N và hệ số phạt A."
        )
    if mode == "hybrid":
        warnings = [
            f"Chế độ QUBO hybrid: QUBO chọn {cardinality} mã bằng bộ giải {solver_used}, sau đó SLSQP phân bổ tỷ trọng liên tục (sàn {min_weight:.2%}, trần 40%).",
            "Đây là mô phỏng CPU, không phải chạy trên máy lượng tử thật.",
        ]
    else:
        warnings = [
            f"Chế độ QUBO: chọn {cardinality} mã (tỷ trọng đều {1 / cardinality:.2%}) bằng bộ giải {solver_used}; không phải phân bổ liên tục Markowitz.",
            "Đây là mô phỏng CPU, không phải chạy trên máy lượng tử thật.",
        ]
    return weights, details, warnings


def optimize_portfolio(
    data_year: int,
    tickers: list[str],
    gamma: float,
    delta: float,
    accepted_osint_levels: dict[str, int] | None = None,
    method: str = "markowitz",
    qubo: dict[str, Any] | None = None,
) -> dict[str, Any]:
    tickers = [ticker.strip().upper() for ticker in tickers]
    method = (method or "markowitz").lower()
    if method not in ("markowitz", "qubo"):
        raise HTTPException(status_code=422, detail="method phải là 'markowitz' hoặc 'qubo'.")
    if len(set(tickers)) != len(tickers):
        raise HTTPException(status_code=422, detail="Danh sách mã bị lặp.")
    if len(tickers) * WEIGHT_MIN > 1 or len(tickers) * WEIGHT_MAX < 1:
        raise HTTPException(status_code=422, detail="Với trần 40% mỗi mã, cần chọn ít nhất 3 mã.")

    engine = load_data_file("financial_engine.json")
    records_by_ticker = {record["ticker"]: record for record in engine["records"] if record["dataYear"] == data_year}
    missing = [ticker for ticker in tickers if ticker not in records_by_ticker]
    if missing:
        raise HTTPException(status_code=422, detail=f"Không có dữ liệu năm {data_year} cho: {', '.join(missing)}.")
    records = [records_by_ticker[ticker] for ticker in tickers]

    penalties = engine["penaltyTable"]
    accepted_osint_levels = accepted_osint_levels or {}
    for record in records:
        ticker = record["ticker"]
        accepted = accepted_osint_levels.get(ticker, 0)
        if accepted not in (0, 1, 2, 3):
            raise HTTPException(status_code=422, detail=f"Mức OSINT không hợp lệ cho {ticker}.")
        altman = record["calculated"]["altman"]
        current_level = record["calculated"]["osint"]["penaltyLevel"]
        level = max(current_level, accepted)
        if level > current_level:
            altman["rFinTotal"] = altman["rFinBase"] + penalties[str(level)]

    price_rows = _load_prices()
    # Point-in-time: chỉ dùng giá trước ngày ra quyết định của kỳ (nếu bản ghi có), không dùng giá đến 31/12.
    decision_date = records[0].get("decisionDate")
    cutoff = date.fromisoformat(decision_date) - timedelta(days=1) if decision_date else None
    covariance, _market_returns, market_variance, observations, window = _annualized_covariance(price_rows, tickers, data_year, cutoff)
    market = engine["params"]["market"].get(str(data_year))
    if not market or market_variance <= 0:
        raise HTTPException(status_code=422, detail=f"Không có MRP hợp lệ cho năm {data_year}.")
    lam = float(market["marketRiskPremium"]) / market_variance
    mu = np.asarray([record["calculated"]["returns"]["capmExpected"] for record in records], dtype=float)
    esg = np.asarray([record["calculated"]["esg"]["total"] for record in records], dtype=float)
    risk = np.asarray([record["calculated"]["altman"]["rFinTotal"] for record in records], dtype=float)

    scores = mu + gamma * esg - delta * risk
    classical_weights = _solve(scores, covariance, lam)
    qubo_details = None
    if method == "qubo":
        weights, qubo_details, qubo_warnings = _qubo_portfolio(tickers, scores, covariance, lam, qubo)
        index_by_ticker = {ticker: index for index, ticker in enumerate(tickers)}
        equal_weights = np.zeros(len(tickers), dtype=float)
        equal_weights[[index_by_ticker[ticker] for ticker in qubo_details["selectedTickers"]]] = 1.0 / len(qubo_details["selectedTickers"])
        qubo_details["equalWeightMetrics"] = _portfolio_metrics(equal_weights, records, covariance)
    else:
        weights = classical_weights
        qubo_warnings = []
    baseline_weights = _solve(mu, covariance, lam)
    warnings = [
        "Bộ tham số notebook khởi đầu γ=0,30 và δ=0,25 được chọn ex-post trên kết quả 2022–2025; kiểm định ngoài mẫu (walk-forward) chọn γ≈0,7, δ≈0,2.",
        "Lợi suất lịch sử năm dự báo chỉ dùng để đối chiếu; không phải dự báo hay cam kết lợi nhuận.",
        *_price_validation_warnings(price_rows, records),
        *qubo_warnings,
    ]
    if any(record.get("calculated", {}).get("esg", {}).get("status") in ("provisional", "pending_review") for record in records):
        warnings.append("Điểm ESG do AI trích từ báo cáo (có trang và câu trích), nhóm đang duyệt mẫu; điểm là tạm thời và có ảnh hưởng đến trọng số danh mục ESG-aware.")
    if market.get("provisional"):
        warnings.append(f"Rf/MRP của kỳ này đang tạm dùng giá trị năm trước: {market.get('source', '')}.")
    unreviewed = [record["ticker"] for record in records if record["calculated"]["osint"].get("reviewed") is False]
    if unreviewed:
        warnings.append(f"Chưa rà soát lịch sử xử phạt (OSINT) của: {', '.join(unreviewed)}; P_OSINT = 0 nghĩa là chưa rà soát, không phải không có vi phạm.")
    return {
        "status": "prototype",
        "method": method,
        "qubo": qubo_details,
        "dataYear": data_year,
        "forecastYear": int(records[0]["forecastYear"]),
        "esgDataYear": int(records[0]["calculated"]["esg"]["sourceYear"]),
        "decisionDate": records[0].get("decisionDate"),
        "riskFreeRate": float(market["riskFree"]),
        "riskFreeSource": str(market.get("source", "")),
        "tickers": tickers,
        "gamma": gamma,
        "delta": delta,
        "riskAversionLambda": lam,
        "windowStart": window["windowStart"],
        "windowEnd": window["windowEnd"],
        "windowMonths": WINDOW_MONTHS,
        "returnFrequency": "weekly",
        "observations": observations,
        "commonObservations": window["commonObservations"],
        "covarianceShrinkage": window["shrinkage"],
        "weights": {ticker: float(weight) for ticker, weight in zip(tickers, weights)},
        "classicalWeights": {ticker: float(weight) for ticker, weight in zip(tickers, classical_weights)},
        "baselineWeights": {ticker: float(weight) for ticker, weight in zip(tickers, baseline_weights)},
        "metrics": _portfolio_metrics(weights, records, covariance),
        "classicalMetrics": _portfolio_metrics(classical_weights, records, covariance),
        "baselineMetrics": _portfolio_metrics(baseline_weights, records, covariance),
        "warnings": warnings,
        "source": (
            "Kaggle notebook portfolio_esg.py; covariance: lợi suất tuần 24 tháng (giá điều chỉnh VNDirect, VN-Index), co rút Ledoit-Wolf."
            + (
                " Phương án QUBO hybrid: QUBO chọn tập K mã (support), SLSQP tối ưu tỷ trọng liên tục trên đúng K mã; "
                "bộ giải vét cạn / simulated annealing / QAOA mô phỏng vector trạng thái chạy trên CPU."
                if method == "qubo" and qubo_details and qubo_details.get("mode") == "hybrid"
                else " Phương án QUBO: chọn K mã tỷ trọng đều, giải bằng vét cạn / simulated annealing / QAOA mô phỏng vector trạng thái."
                if method == "qubo"
                else ""
            )
        ),
    }
