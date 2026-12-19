Xuất dữ liệu 154 mã (31 mã F&B tầng 1 + 123 mã phi tài chính thuộc 10 nhóm ngành), theo NGÀY RA QUYẾT ĐỊNH.

Cùng quy ước và cùng công thức với scripts/du_lieu_31_ma/xuat_du_lieu_web.py:
  Năm dữ liệu t (2021–2025) ↔ ngày quyết định D = 1/5/(t+1); kỳ hiện tại 2026 ↔ D = 27/12/2026 (dự báo 2027).
  - Tài chính: kỳ mới nhất đã khả dụng trước D (BCTC năm kiểm toán; nếu chưa có thì 4 quý gần nhất).
  - Giá đóng cửa, số cổ phiếu, beta tuần 24 tháng: đến phiên cuối trước D.
    Giá 123 mã mới được cắt cùng ngày cuối với 31 mã để kỳ 2026 dùng chung một mốc giá.
  - ESG: báo cáo năm t, chỉ ô máy tự kiểm tra OK (ô khác = thiếu); E_02 = E_01 / doanh thu (tỷ đồng).
  - Rf, MRP: theo năm dữ liệu t.
  - Altman Z: công thức Z gốc (như 31 mã). Z″ cho ngành không sản xuất CHƯA áp dụng (chờ nhóm Tài chính chốt).
  - ESG_Total trong kiem_tra.csv: phân vị TRONG CÙNG NHÓM NGÀNH (cột Nhom_nganh của cong_ty.csv), trọng số
    chung 0,40E / 0,35S / 0,25G. Nhóm F&B vì vậy cho đúng kết quả của bộ 31 mã.
    TRỌNG SỐ E/S/G THEO TỪNG NGÀNH CHƯA CHỐT: hiện dùng tạm bộ trọng số chung cho mọi ngành.
  - Chưa áp dụng giới hạn tỷ trọng theo ngành và ngưỡng tối thiểu số chỉ số ESG (chờ nhóm chốt).
Dữ liệu tài chính là số liệu thô từ BCTC (tỷ đồng) của kỳ đã khả dụng; X1–X5, Z, R_fin, CAPM, ESG_Total trong
kiem_tra.csv là số do code tính từ số liệu thô đó.

Ghi vào <repo>/data/du_lieu_154_ma/ (KHÔNG đụng data/du_lieu_31_ma và data/market_prices_*.csv mà web đang dùng):
  cong_ty.csv, GOC_ZSCORE.csv, GOC_RREAL.csv, GOC_ESG.csv, kiem_tra.csv,
  market_prices_monthly.csv, market_prices_weekly.csv (154 mã + VNINDEX).
Sinh bởi: scripts/du_lieu_154_ma/xuat_du_lieu_154.py — xuat_du_lieu_154.py [đường_dẫn_repo]   (cần numpy, scipy; dữ liệu gốc ở $QRT_NGUON)
