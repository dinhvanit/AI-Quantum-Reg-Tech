# Dữ liệu 31 mã cho web, backtest và thử nghiệm QUBO

Các script trong thư mục này sinh `data/du_lieu_31_ma/` (đầu vào của `npm run data`) và các kết quả kiểm định.
Chúng đọc dữ liệu gốc **không nằm trong repo** (phản hồi API VNDirect khoảng 60 MB, kết quả trích ESG kèm trang và câu trích).
Đặt biến `QRT_NGUON` trỏ tới thư mục chứa `du_lieu_tai_chinh_54_ma/ket_qua/raw` và `trich_esg/ket_qua`
(mặc định `~/Downloads/QuantumRegTech_Bao_cao_Vong2`). Cần Python 3.9+ với `numpy`, `scipy`.

| Script | Việc |
|---|---|
| `lay_so_lieu_quy.py` | BCTC quý, ngày khả dụng từng kỳ (năm: max(hạn 90 ngày, ngày VNDirect nhập, ngày file kiểm toán); quý: ngày nhập), TTM |
| `xuat_du_lieu_web.py [repo]` | Xuất `data/du_lieu_31_ma/*.csv` theo ngày ra quyết định; ghi đè `data/market_prices_{monthly,weekly}.csv` (31 mã + VNINDEX) |
| `backtest.py` | Backtest point-in-time: mua 1/5 các năm 2022–2026, giữ 12 tháng; so với Markowitz thuần, chia đều, VN-Index |
| `ngoai_mau.py` | Kiểm định ngoài mẫu (walk-forward): chọn γ, δ chỉ từ các kỳ đã kết thúc trước ngày mua |
| `qubo.py` | Thử nghiệm QUBO chọn K mã: vét cạn, simulated annealing, QAOA **mô phỏng** (vector trạng thái, không phải phần cứng lượng tử) |

Kết quả ghi vào `ket_qua/` cạnh script (không commit).
