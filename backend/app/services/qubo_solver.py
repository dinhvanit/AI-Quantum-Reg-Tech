"""QUBO / QAOA simulation helpers for the cardinality-constrained portfolio selection.

Bài toán (x_i = 1 nếu chọn mã i, tỷ trọng mỗi mã được chọn = 1/K):

    a_i = μ_i (CAPM) + γ·ESG_i − δ·R_fin,i
    E(x) = − (1/K)·Σ a_i x_i + (λ / (2 K²))·xᵀΣx + A·(Σ x_i − K)²

Viết dưới dạng QUBO E(x) = xᵀQx + c, x ∈ {0, 1}^N. Ba bộ giải:
  - exact: vét cạn các tổ hợp đúng K mã (chuẩn so sánh, N ≤ 16).
  - sa: simulated annealing (trao đổi 1 mã trong/ngoài, luôn giữ đúng K).
  - qaoa: mô phỏng vector trạng thái 2^N bằng numpy (N ≤ 14), không phải phần cứng lượng tử.
    mixer="xy" giữ ràng buộc đúng K mã (trạng thái đầu Dicke, mixer XY trên vòng);
    mixer="standard" là QAOA chuẩn với cost Hamiltonian gồm cả hệ số phạt A.

Mọi kết quả ở đây là mô phỏng trên CPU. Không có tuyên bố quantum advantage hay chạy trên máy lượng tử thật.
"""
from __future__ import annotations

import itertools
import time
from typing import Any

import numpy as np
from scipy.optimize import minimize

EXACT_MAX_QUBITS = 16
QAOA_MAX_QUBITS = 14
DEFAULT_CANDIDATE_LIMIT = 12
DEFAULT_SA_STEPS = 20_000
DEFAULT_SA_RESTARTS = 4
DEFAULT_QAOA_LAYERS = 2
DEFAULT_QAOA_RESTARTS = 3
DEFAULT_QAOA_MAXITER = 180
DEFAULT_SHOTS = 2_000
DEFAULT_SEED = 2026


def default_cardinality(n: int) -> int:
    """K mặc định: 5 nếu đủ ứng viên; với danh sách nhỏ chừa ít nhất một mã để lựa chọn."""
    if n <= 3:
        return n
    if n == 4:
        return 3
    if n == 5:
        return 4
    return 5


def build_qubo(
    a: np.ndarray,
    sigma: np.ndarray,
    lam: float,
    cardinality: int,
    penalty: float | None = None,
) -> tuple[np.ndarray, float, float]:
    """Trả về (Q, const, penalty) sao cho E(x) = xᵀQx + const, Q đối xứng."""
    a = np.asarray(a, dtype=float)
    sigma = np.asarray(sigma, dtype=float)
    n = a.size
    if n == 0 or sigma.shape != (n, n):
        raise ValueError("Kích thước a và sigma không hợp lệ cho QUBO.")
    if not 1 <= cardinality <= n:
        raise ValueError(f"Cần 1 ≤ K ≤ N (K={cardinality}, N={n}).")
    sigma = 0.5 * (sigma + sigma.T)
    if penalty is None:
        penalty = 2.0 * (
            float(np.abs(a).max()) / cardinality
            + (float(lam) / 2.0) / cardinality**2 * float(np.abs(sigma).sum())
        )
        if penalty <= 0:
            penalty = 1.0
    penalty = float(penalty)
    q = (float(lam) / 2.0) / cardinality**2 * sigma.copy()
    q[np.diag_indices(n)] += -a / cardinality + penalty * (1 - 2 * cardinality)
    q += penalty * (np.ones((n, n)) - np.eye(n))
    return q, penalty * cardinality**2, penalty


def qubo_energy(q: np.ndarray, const: float, x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    return float(x @ q @ x + const)


def energy_spectrum(q: np.ndarray, const: float, n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Toàn bộ 2^N trạng thái: (năng lượng, bits float (2^N, N), index). Dùng cho QAOA và vét cạn nhỏ."""
    if n > EXACT_MAX_QUBITS:
        raise ValueError(f"Chỉ liệt kê tối đa {EXACT_MAX_QUBITS} qubit.")
    indices = np.arange(1 << n)
    bits = ((indices[:, None] >> np.arange(n)) & 1).astype(float)
    energies = np.einsum("bi,ij,bj->b", bits, q, bits) + const
    return energies, bits, indices


def exact_qubo(q: np.ndarray, const: float, cardinality: int) -> dict[str, Any]:
    n = q.shape[0]
    if n > EXACT_MAX_QUBITS:
        raise ValueError(f"Vét cạn chỉ hỗ trợ tối đa {EXACT_MAX_QUBITS} mã ứng viên (đang có {n}).")
    energies, bits, indices = energy_spectrum(q, const, n)
    feasible = bits.sum(axis=1) == cardinality
    feasible_idx = np.flatnonzero(feasible)
    best_pos = feasible_idx[int(np.argmin(energies[feasible_idx]))]
    best_energy = float(energies[best_pos])
    optimal_mask = feasible & np.isclose(energies, best_energy, rtol=0.0, atol=1e-12)
    best_x = bits[best_pos].copy()
    return {
        "x": best_x,
        "energy": best_energy,
        "optimalEnergy": best_energy,
        "optimalX": best_x,
        "optimalCount": int(optimal_mask.sum()),
        "energies": energies,
        "bits": bits,
        "indices": indices,
        "feasible": feasible,
    }


def simulated_annealing(
    q: np.ndarray,
    const: float,
    cardinality: int,
    *,
    seed: int = DEFAULT_SEED,
    steps: int = DEFAULT_SA_STEPS,
    restarts: int = DEFAULT_SA_RESTARTS,
) -> dict[str, Any]:
    """Simulated annealing với bước đổi 1 mã trong danh mục lấy 1 mã ngoài (luôn giữ đúng K)."""
    n = q.shape[0]
    rng = np.random.default_rng(seed)
    scale = float(np.max(np.abs(q))) if n else 1.0
    temp0 = max(0.05 * scale, 1e-6)
    best_x = np.zeros(n)
    best_energy = float("inf")
    started = time.perf_counter()
    for _ in range(max(1, restarts)):
        chosen = rng.choice(n, cardinality, replace=False)
        x = np.zeros(n)
        x[chosen] = 1.0
        on = chosen.copy()
        off = np.setdiff1d(np.arange(n), chosen)
        h = q @ x
        energy = float(x @ h + const)
        current_x = x.copy()
        for step in range(steps):
            temperature = temp0 * (1.0 - step / steps) + 1e-9
            i_pos = int(rng.integers(0, len(on)))
            j_pos = int(rng.integers(0, len(off)))
            i, j = int(on[i_pos]), int(off[j_pos])
            delta = -2.0 * h[i] + q[i, i] + 2.0 * h[j] + q[j, j] - 2.0 * q[i, j]
            if delta < 0 or rng.random() < np.exp(-delta / temperature):
                current_x[i] = 0.0
                current_x[j] = 1.0
                h = h - q[:, i] + q[:, j]
                energy += delta
                on[i_pos], off[j_pos] = j, i
                if energy < best_energy:
                    best_energy = energy
                    best_x = current_x.copy()
    best_energy = qubo_energy(q, const, best_x)
    return {
        "x": best_x,
        "energy": best_energy,
        "elapsedMs": round((time.perf_counter() - started) * 1000, 1),
        "steps": steps,
        "restarts": restarts,
    }


def _bits_to_probability_sum(prob: np.ndarray, mask: np.ndarray) -> float:
    return float(prob[mask].sum()) if mask.any() else 0.0


def qaoa_simulate(
    q: np.ndarray,
    const: float,
    cardinality: int,
    *,
    mixer: str = "xy",
    layers: int = DEFAULT_QAOA_LAYERS,
    restarts: int = DEFAULT_QAOA_RESTARTS,
    maxiter: int = DEFAULT_QAOA_MAXITER,
    shots: int = DEFAULT_SHOTS,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Mô phỏng QAOA bằng vector trạng thái numpy trên CPU (không phải máy lượng tử thật).

    mixer="xy": trạng thái đầu là chồng chập đều các tổ hợp đúng K mã (Dicke), mixer XY trên vòng
    chỉ hoán đổi 01 ↔ 10 nên luôn giữ ràng buộc Σx = K (không cần hệ số phạt trong Hamiltonian).
    mixer="standard": |+>^N, cost gồm cả hệ số phạt A, mixer X trên từng qubit.
    """
    n = q.shape[0]
    if n > QAOA_MAX_QUBITS:
        raise ValueError(f"QAOA mô phỏng chỉ hỗ trợ tối đa {QAOA_MAX_QUBITS} qubit (đang có {n}).")
    if mixer not in ("xy", "standard"):
        raise ValueError("mixer phải là 'xy' hoặc 'standard'.")
    if not 1 <= cardinality <= n:
        raise ValueError(f"Cần 1 ≤ K ≤ N (K={cardinality}, N={n}).")
    rng = np.random.default_rng(seed)
    started = time.perf_counter()
    energies, bits, _ = energy_spectrum(q, const, n)
    feasible = bits.sum(axis=1) == cardinality
    dimension = 1 << n
    feasible_count = int(feasible.sum())
    if feasible_count == 0:
        raise ValueError("Không có trạng thái khả thi với K đã chọn.")

    if mixer == "xy":
        feasible_energies = energies[feasible]
        mean = float(feasible_energies.mean())
        std = float(feasible_energies.std())
        normalized = np.where(feasible, (energies - mean) / std, 0.0) if std > 0 else np.zeros(dimension)
        psi0 = np.where(feasible, 1.0, 0.0).astype(complex)
        psi0 /= np.linalg.norm(psi0)
    else:
        mean = float(energies.mean())
        std = float(energies.std())
        normalized = (energies - mean) / std if std > 0 else np.zeros(dimension)
        psi0 = np.full(dimension, 1.0 / np.sqrt(dimension), dtype=complex)

    indices = np.arange(dimension)
    if mixer == "xy":
        # Cặp kề nhau trên vòng (q, q+1) — phần cứng chỉ cần tương tác lân cận.
        pairs = []
        for q_index in range(n):
            r_index = (q_index + 1) % n
            bit_q = (indices >> q_index) & 1
            bit_r = (indices >> r_index) & 1
            source = indices[(bit_q == 0) & (bit_r == 1)]
            target = source ^ (1 << q_index) ^ (1 << r_index)
            pairs.append((source, target))
        even_pairs = pairs[0::2]
        odd_pairs = pairs[1::2]
    else:
        mixer_pairs = []
        for q_index in range(n):
            low = indices[((indices >> q_index) & 1) == 0]
            mixer_pairs.append((low, low | (1 << q_index)))

    def statevector(theta: np.ndarray) -> np.ndarray:
        psi = psi0.copy()
        for layer in range(layers):
            psi = psi * np.exp(-1j * theta[layer] * normalized)
            cos_beta = float(np.cos(theta[layers + layer]))
            sin_beta = -1j * float(np.sin(theta[layers + layer]))
            if mixer == "xy":
                for group in (even_pairs, odd_pairs):
                    for source, target in group:
                        a = psi[source].copy()
                        b = psi[target].copy()
                        psi[source] = cos_beta * a + sin_beta * b
                        psi[target] = sin_beta * a + cos_beta * b
            else:
                for low, high in mixer_pairs:
                    a = psi[low].copy()
                    b = psi[high].copy()
                    psi[low] = cos_beta * a + sin_beta * b
                    psi[high] = sin_beta * a + cos_beta * b
        return psi

    def expectation(theta: np.ndarray) -> float:
        psi = statevector(theta)
        probability = np.abs(psi) ** 2
        return float(probability @ normalized)

    best = None
    for _ in range(max(1, restarts)):
        theta0 = np.concatenate([
            rng.uniform(0.0, 1.0, layers),
            rng.uniform(0.0, np.pi / 2.0, layers),
        ])
        result = minimize(expectation, theta0, method="COBYLA", options={"maxiter": maxiter, "rhobeg": 0.5})
        if best is None or result.fun < best.fun:
            best = result
    psi = statevector(best.x)
    probability = np.abs(psi) ** 2
    probability /= probability.sum()

    feasible_positions = np.flatnonzero(feasible)
    best_feasible_position = int(feasible_positions[int(np.argmin(energies[feasible_positions]))])
    best_energy = float(energies[best_feasible_position])
    optimal_mask = feasible & np.isclose(energies, best_energy, rtol=0.0, atol=1e-12)
    probability_optimal = _bits_to_probability_sum(probability, optimal_mask)
    probability_feasible = _bits_to_probability_sum(probability, feasible)
    uniform_probability_optimal = float(optimal_mask.sum()) / dimension
    uniform_probability_feasible = feasible_count / dimension

    samples = rng.choice(dimension, size=max(1, shots), p=probability / probability.sum())
    feasible_samples = [int(index) for index in samples if feasible[int(index)]]
    if feasible_samples:
        sample_position = min(feasible_samples, key=lambda index: float(energies[index]))
        sample_feasible = True
    else:
        # Không có mẫu khả thi (hiếm khi xảy ra với mixer XY): lấy trạng thái khả thi có xác suất cao nhất.
        sample_position = int(feasible_positions[int(np.argmax(probability[feasible_positions]))])
        sample_feasible = False

    feasible_weights = probability[feasible]
    conditional_expected_energy = (
        float((feasible_weights * energies[feasible]).sum() / feasible_weights.sum())
        if feasible_weights.sum() > 0
        else best_energy
    )
    worst_energy = float(energies[feasible].max())
    if worst_energy > best_energy:
        approximation_ratio = (worst_energy - conditional_expected_energy) / (worst_energy - best_energy)
    else:
        approximation_ratio = 1.0

    sample_x = bits[sample_position].copy()
    return {
        "x": sample_x,
        "energy": float(energies[sample_position]),
        "optimalEnergy": best_energy,
        "optimalX": bits[best_feasible_position].copy(),
        "optimalCount": int(optimal_mask.sum()),
        "matchesOptimal": bool(np.isclose(energies[sample_position], best_energy, rtol=0.0, atol=1e-12)),
        "sampleFeasible": sample_feasible,
        "probabilityOptimal": probability_optimal,
        "probabilityFeasible": probability_feasible,
        "uniformProbabilityOptimal": uniform_probability_optimal,
        "uniformProbabilityFeasible": uniform_probability_feasible,
        "conditionalOptimalProbability": probability_optimal / probability_feasible if probability_feasible > 0 else 0.0,
        "conditionalExpectedEnergy": conditional_expected_energy,
        "approximationRatio": float(max(0.0, min(1.0, approximation_ratio))),
        "mixer": mixer,
        "layers": layers,
        "restarts": restarts,
        "maxiter": maxiter,
        "shots": shots,
        "parameters": [float(value) for value in best.x],
        "elapsedMs": round((time.perf_counter() - started) * 1000, 1),
    }


def solve_qubo(
    a: np.ndarray,
    sigma: np.ndarray,
    lam: float,
    cardinality: int,
    *,
    solver: str = "auto",
    penalty: float | None = None,
    seed: int = DEFAULT_SEED,
    sa_steps: int = DEFAULT_SA_STEPS,
    sa_restarts: int = DEFAULT_SA_RESTARTS,
    qaoa_layers: int = DEFAULT_QAOA_LAYERS,
    qaoa_restarts: int = DEFAULT_QAOA_RESTARTS,
    qaoa_maxiter: int = DEFAULT_QAOA_MAXITER,
    qaoa_mixer: str = "xy",
    shots: int = DEFAULT_SHOTS,
) -> dict[str, Any]:
    """Giải QUBO theo solver yêu cầu; trả về x, năng lượng và thông tin so sánh với vét cạn khi có thể."""
    q, const, used_penalty = build_qubo(a, sigma, lam, cardinality, penalty)
    n = q.shape[0]
    requested = solver
    if solver == "auto":
        if n <= 4:
            solver = "exact"
        elif n <= 12:
            solver = "qaoa"
        else:
            solver = "sa"
    if solver == "exact":
        if n > EXACT_MAX_QUBITS:
            raise ValueError(f"Vét cạn chỉ hỗ trợ tối đa {EXACT_MAX_QUBITS} mã ứng viên.")
        result = exact_qubo(q, const, cardinality)
        result.update(
            solverUsed="exact",
            elapsedMs=0.0,
            matchesOptimal=True,
            approximationRatio=1.0,
            optimalCount=result.get("optimalCount", 1),
        )
    elif solver == "sa":
        started = time.perf_counter()
        result = simulated_annealing(q, const, cardinality, seed=seed, steps=sa_steps, restarts=sa_restarts)
        result["solverUsed"] = "sa"
        if n <= EXACT_MAX_QUBITS:
            reference = exact_qubo(q, const, cardinality)
            result["optimalEnergy"] = reference["optimalEnergy"]
            result["optimalX"] = reference["optimalX"]
            result["matchesOptimal"] = bool(np.isclose(result["energy"], reference["optimalEnergy"], rtol=0.0, atol=1e-9))
            result["approximationRatio"] = 1.0 if result["matchesOptimal"] else 0.0
        else:
            result["optimalEnergy"] = None
            result["optimalX"] = None
            result["matchesOptimal"] = None
            result["approximationRatio"] = None
        result.setdefault("elapsedMs", round((time.perf_counter() - started) * 1000, 1))
    elif solver == "qaoa":
        if n > QAOA_MAX_QUBITS:
            raise ValueError(f"QAOA mô phỏng chỉ hỗ trợ tối đa {QAOA_MAX_QUBITS} qubit (đang có {n}).")
        result = qaoa_simulate(
            q,
            const,
            cardinality,
            mixer=qaoa_mixer,
            layers=qaoa_layers,
            restarts=qaoa_restarts,
            maxiter=qaoa_maxiter,
            shots=shots,
            seed=seed,
        )
        result["solverUsed"] = "qaoa"
    else:
        raise ValueError("solver phải là 'auto', 'exact', 'sa' hoặc 'qaoa'.")
    result.update(solverRequested=requested, penalty=used_penalty, matrix=q, const=const, cardinality=cardinality)
    return result


def top_candidates(scores: np.ndarray, limit: int) -> np.ndarray:
    """Chỉ số các mã có điểm a_i cao nhất (ổn định theo thứ tự đầu vào khi bằng nhau)."""
    limit = max(1, min(int(limit), len(scores)))
    return np.argsort(-np.asarray(scores, dtype=float), kind="stable")[:limit]
