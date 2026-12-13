Xuất dữ liệu 31 mã tầng 1 cho web (repo AI-Quantum-Reg-Tech), theo quy ước NGÀY RA QUYẾT ĐỊNH.

Năm dữ liệu t (2021–2025) ↔ ngày quyết định D = 1/5/(t+1), nắm giữ đến 1/5/(t+2) (năm dự báo t+1).
Tại D chỉ dùng dữ liệu đã công bố trước D (cùng cách tính với backtest.py):
  - Tài chính: kỳ mới nhất đã khả dụng (BCTC năm kiểm toán; nếu chưa có thì 4 quý gần nhất).
  - Giá đóng cửa thực, số cổ phiếu, beta tuần 24 tháng: đến phiên cuối trước D.
  - ESG: báo cáo năm t, chỉ ô máy tự kiểm tra OK (ô khác = thiếu); E_02 = E_01 / doanh thu (tỷ đồng).
  - Rf, MRP: theo năm dữ liệu t (sheet Params).
Lợi suất thực tế: giá điều chỉnh phiên cuối trước D → phiên cuối trước 1/5/(t+2); để trống nếu kỳ chưa kết thúc.

Ghi vào <repo>/data/du_lieu_31_ma/:
  cong_ty.csv, GOC_ZSCORE.csv, GOC_RREAL.csv, GOC_ESG.csv,
  kiem_tra.csv (X1–X5, Z, R_fin, CAPM do Python tính — để build JS đối chiếu chéo).
và ghi đè <repo>/data/market_prices_monthly.csv, market_prices_weekly.csv (31 mã + VNINDEX).
Sinh bởi: scripts/du_lieu_31_ma/xuat_du_lieu_web.py — xuat_du_lieu_web.py [đường_dẫn_repo]
