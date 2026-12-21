# Lõi lượng tử – QUBO / QAOA mô phỏng cho danh mục

> **Trạng thái:** mô phỏng CPU. Các bộ giải chạy trên CPU bằng NumPy/SciPy; **không** chạy trên phần cứng lượng tử thật và không tuyên bố quantum advantage.

## 1. Bài toán

Markowitz + ESG cổ điển tối ưu tỷ trọng liên tục:

```text
maximize  wᵀa − (λ/2)·wᵀΣw
aᵢ = μᵢ (CAPM) + γ·ESGᵢ − δ·R_fin,ᵢ
λ  = MRP / phương sai năm hoá của VN-Index
Σwᵢ = 1, 0 ≤ wᵢ ≤ 40%
```

QUBO là bài toán tối ưu nhị phân `x ∈ {0,1}^N`. Có hai chế độ:

- **`mode="equal"` (tham chiếu):** QUBO chọn đúng K mã, tỷ trọng đều `wᵢ = xᵢ / K`
  (cùng cách đặt bài toán của `scripts/du_lieu_31_ma/qubo.py`).
- **`mode="hybrid"` (khuyến nghị):** QUBO chọn tập K mã (support) bằng mô hình xấp xỉ
  tỷ trọng đều; sau đó SLSQP tối ưu tỷ trọng liên tục trên đúng K mã đó với
  `w_min ≤ wᵢ ≤ 40%`, `Σwᵢ = 1`.

Hàm năng lượng QUBO dùng cho bước chọn support:

```text
E(x) = −(1/K)·Σ aᵢxᵢ + (λ/(2K²))·xᵀΣx + A·(Σxᵢ − K)²
```

- Số hạng đầu là lợi suất kỳ vọng (UC càng cao càng tốt → năng lượng càng âm).
- Số hạng thứ hai là rủi ro phương sai danh mục từ `Σ` (lợi suất tuần 24 tháng, Ledoit-Wolf).
- Số hạng thứ ba là hình phạt cardinality; `A` được chọn tự động đủ lớn để buộc `Σxᵢ = K`.
- Vì `xᵢ² = xᵢ`, biểu diễn thành ma trận đối xứng `Q` và hằng số `c`:

```text
E(x) = xᵀQx + c
Q = (λ/2K²)·Σ  +  diag(−a/K + A(1−2K))  +  A·(ones − I)
c = A·K²
```

Kiểm tra lại: `Σxᵢ = K` ⇒ `A(Σxᵢ − K)² = 0`; nếu lệch, hình phạt tăng theo bình phương.

## 2. Lọc ứng viên và phạm vi quét (cổ điển)

QAOA mô phỏng vector trạng thái có chi phí bộ nhớ `2^N`. Do đó:

- **QAOA mô phỏng** chỉ chạy tối đa 14 mã, **vét cạn** tối đa 16 mã.
- **Simulated Annealing (SA)** chạy được toàn bộ universe (153 mã hiện có năm 2026);
  UI mặc định chọn “Toàn bộ mã đang chọn” cho chế độ QUBO; với > 12 mã bộ giải `auto`
  tự chuyển sang SA. Đây là heuristic QUBO cổ điển trên CPU, không phải phần cứng lượng tử.
- Tùy chọn “Top 12 theo aᵢ” vẫn giữ để chạy QAOA mô phỏng nhẹ; bước lọc này là cổ điển
  và được ghi rõ trong `qubo.caveats`.

Không có yêu cầu bắt buộc phải có “24–40 mã”: đó chỉ là gợi ý kích thước candidate pool
trước đây. Final holdings là K mã người dùng chọn (mặc định 5; K ≥ 3 do trần 40%).

## 3. Ba bộ giải trong backend

Module: `backend/app/services/qubo_solver.py`; tích hợp tại `POST /api/v1/portfolio/optimize`.

| `solver` | Cách giải | Ghi chú |
|---|---|---|
| `exact` | Vét cạn mọi tổ hợp đúng K mã | Chuẩn so sánh, tối đa 16 ứng viên |
| `sa` | Simulated Annealing, bước đổi 1 mã trong/ngoài danh mục | Luôn giữ đúng K; seed cố định |
| `qaoa` | QAOA mô phỏng vector trạng thái `2^N` bằng NumPy, tối ưu tham số COBYLA | Tối đa 14 qubit; mặc định `mixer="xy"` |
| `auto` | `exact` nếu N ≤ 4, `qaoa` nếu N ≤ 12, còn lại `sa` | Mặc định |

QAOA có hai mixer:

- **`xy` (mặc định):** trạng thái đầu là chồng chập đều các tổ hợp đúng K mã (Dicke state), mixer
  XY trên vòng lân cận chỉ hoán đổi `01 ↔ 10` nên **luôn giữ ràng buộc `Σxᵢ = K`**; không cần
  hệ số phạt trong Hamiltonian. Phù hợp phần cứng chỉ có tương tác gần.
- **`standard`:** `|+⟩^N`, cost Hamiltonian gồm cả hệ số phạt `A`, mixer X từng qubit; trả thêm
  `probabilityFeasible` để thấy xác suất rơi vào trạng thái đủ K mã.

Thông số mặc định: `layers=2`, `restarts=3`, `maxiter=180`, `shots=2000`, `seed=2026`,
`sa_steps=20000`, `sa_restarts=4`. Tất cả có thể truyền qua request (xem mục 4).

## 4. API

`POST /api/v1/portfolio/optimize` giữ tương thích ngược: không truyền `method` thì mặc định
`"markowitz"`.

```json
{
  "data_year": 2026,
  "tickers": ["VNM", "MSN", "SAB", "MCH", "KDC", "PAN", "QNS", "MCM", "DBC", "HAG"],
  "gamma": 0.3,
  "delta": 0.25,
  "accepted_osint_levels": {},
  "method": "qubo",
  "qubo": {
    "mode": "hybrid",
    "cardinality": 5,
    "solver": "sa",
    "candidate_limit": 153,
    "min_weight": 0.02,
    "mixer": "xy",
    "layers": 2,
    "restarts": 3,
    "maxiter": 180,
    "shots": 2000,
    "seed": 2026
  }
}
```

- `mode`: `"equal"` (mặc định, tương thích ngược) hoặc `"hybrid"` (QUBO chọn K mã +
  SLSQP phân bổ tỷ trọng). Với `hybrid`, `min_weight` (mặc định 2%) là sàn mỗi mã;
  `candidate_limit` có thể bằng toàn bộ số mã (tối đa 160) khi dùng `auto`/`sa`.
- `cardinality` = K; bắt buộc `3 ≤ K ≤ min(candidate_limit, len(tickers))` để tỷ trọng
  không vượt trần 40%. Bỏ trống sẽ dùng mặc định (5 nếu đủ ứng viên).
- Có thể truyền `penalty` (`A`) thủ công; mặc định tự tính từ `a` và `Σ`.

Ví dụ chạy local (sau khi bật FastAPI ở cổng 8000):

```bash
curl -s http://127.0.0.1:8000/api/v1/portfolio/optimize \
  -H 'content-type: application/json' \
  -d '{
    "data_year": 2026,
    "tickers": ["VNM","MSN","SAB","MCH","KDC","PAN","QNS","MCM","DBC","HAG","IDP"],
    "gamma": 0.3, "delta": 0.25,
    "method": "qubo",
    "qubo": {"cardinality": 5, "solver": "qaoa"}
  }'
```

(Trường `tickers` cần các mã không trùng và có dữ liệu năm `data_year`; nên lấy danh sách từ
`GET /api/v1/financial-engine?data_year=2026`.)

### Trường phản hồi chính

Ngoài các trường cũ (`weights`, `metrics`, `baselineWeights`, `warnings`…), phản hồi có thêm:

- `method`: `"markowitz"` | `"qubo"`.
- `classicalWeights` / `classicalMetrics`: lời giải SLSQP của cùng hàm mục tiêu để so sánh.
- `qubo`:
  - `mode`, `weightMethod`, `minWeight`
  - `cardinality` (K), `candidateLimit`, `candidateTickers`, `selectedTickers`
  - `equalWeightMetrics`: metrics nếu cùng support nhưng chia đều 1/K (để so sánh với hybrid)
  - `solverRequested`, `solverUsed`, `penalty`, `constant`
  - `energy` (E(x) của lời giải), `optimalEnergy`, `optimalTickers`, `optimalCount`,
    `matchesOptimal`, `approximationRatio`
  - `matrix` (Q, làm tròn 8 chữ số), `elapsedMs`, `seed`, `caveats`
  - `sa`: `{steps, restarts}` nếu dùng SA
  - `qaoa`: `{mixer, layers, restarts, maxiter, shots, probabilityOptimal, probabilityFeasible,
    uniformProbabilityOptimal, uniformProbabilityFeasible, conditionalOptimalProbability,
    conditionalExpectedEnergy, approximationRatio, parameters, sampleFeasible}` nếu dùng QAOA
- `weights` vẫn là bản đồ đủ mọi mã đã chọn; mã không được chọn có tỷ trọng `0`, K mã được chọn
  có tỷ trọng `1/K`. `metrics` được tính từ chính vector tỷ trọng này.

Lỗi validate trả `422`: K < 3, K > số ứng viên, `candidate_limit` < 3, vét cạn > 16 ứng viên,
QAOA > 14 qubit, hoặc solver/mixer không hợp lệ.

## 5. Giao diện `/portfolio`

Trong thẻ **Tối ưu danh mục**:

1. Chọn chế độ **Markowitz + ESG** hoặc **QUBO / QAOA** (badge tím `QUBO · Hybrid`).
2. Ở chế độ QUBO, chọn `K · số mã được chọn` (3 → tối đa 12 hoặc số mã đang chọn), bộ giải
   (`Tự động`, `QAOA`, `Simulated Annealing`, `Vét cạn`); γ/δ vẫn điều chỉnh điểm `aᵢ`.
3. Kết quả QUBO hiển thị: năng lượng `E(x)`, năng lượng tối ưu vét cạn, có trùng nghiệm tối ưu
   không, tỷ lệ xấp xỉ, thống kê QAOA (P(tối ưu), P(đủ K mã), số mẫu, mixer/lớp) hoặc cấu hình SA,
   kèm các caveat. Bảng phân bổ chỉ liệt kê K mã được chọn (mỗi mã `1/K`), áp dụng luôn vào biểu đồ
   tăng trưởng và badge đổi thành `QUBO · Mô phỏng`.
4. Request được debounce 300 ms khi kéo slider để không gọi liên tục; Next proxy timeout 30 s,
   QAOA mặc định chạy dưới ~1 s với 12 ứng viên trên CPU thông thường.

## 6. Kiểm thử và benchmark

```bash
# Backend test (bao gồm QUBO matrix, exact/SA/QAOA, API service)
cd backend && .venv/bin/python -m pytest -q

# Chạy thử nhanh không cần HTTP
PYTHONPATH=backend backend/.venv/bin/python - <<'PY'
from app.services.portfolio_optimizer import optimize_portfolio
from app.repositories.workbook import load_data_file
engine = load_data_file("financial_engine.json")
tickers = sorted({r["ticker"] for r in engine["records"] if r["dataYear"] == 2026})[:12]
for solver in ("exact", "sa", "qaoa"):
    r = optimize_portfolio(2026, tickers, 0.3, 0.25, method="qubo",
                           qubo={"solver": solver, "cardinality": 5, "candidate_limit": 12})
    q = r["qubo"]
    print(solver, q["selectedTickers"], round(q["energy"], 5),
          "optimal?", q["matchesOptimal"], "ms", q["elapsedMs"])
PY
```

Script nghiên cứu gốc `scripts/du_lieu_31_ma/qubo.py` (so sánh vét cạn / SA / QAOA-X / QAOA-XY,
backtest ngoài mẫu) vẫn giữ nguyên và cần dữ liệu nguồn `$QRT_NGUON`; backend dùng cùng công thức
và cùng cách chọn K mã tỷ trọng đều, nhưng chạy trực tiếp trên dữ liệu 154 mã đã build trong repo.

## 7. Giới hạn và hướng nâng cấp

- **Chưa phải phần cứng lượng tử:** mô phỏng statevector O(2^N) chỉ làm minh hoạ thuật toán; không
  thể coi là bằng chứng quantum advantage.
- **Tỷ trọng:** `mode="equal"` cố định 1/K; `mode="hybrid"` dùng QUBO chọn support rồi
  SLSQP tối ưu tỷ trọng liên tục trên đúng K mã (sàn `min_weight`, trần 40%). Hai bước
  chưa phải đồng tối ưu toàn cục; QUBO vẫn dùng proxy tỷ trọng đều khi chọn support.
- **Ràng buộc rời rạc nâng cao:** chưa mã hoá sector cap / exclusion / turnover trong QUBO;
  đây là hạng mục tiếp theo (có thể thêm hình phạt cặp cho sector cap=1 hoặc biến slack).
- **Lọc ứng viên cổ điển:** nếu chọn top 12 có thể bỏ sót mã tốt cho đa hoá; UI hiện cho
  phép quét toàn bộ mã đang chọn bằng SA.
- **Chạy Qiskit/hardware thật:** cài thêm Qiskit/Ocean, xuất QUBO sang Ising Hamiltonian, dùng
  QAOA/VQE trên simulator hoặc backend lượng tử; cần benchmark cùng điều kiện với baseline cổ điển.
- **Backtest QUBO:** cần so sánh lợi suất/Sharpe ngoài mẫu của phương án chọn K mã so với Markowitz
  và VN-Index trước khi kết luận hiệu quả đầu tư; chưa có trong bản này.
