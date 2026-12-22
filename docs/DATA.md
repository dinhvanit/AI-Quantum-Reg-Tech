# Dữ liệu & Hợp đồng API – QuantumRegTech MVP

> **Nguồn dữ liệu (từ 19/12/2026):** `data/du_lieu_154_ma/` – 154 mã = 31 mã F&B tầng 1 + 123 mã phi tài chính thuộc 10 nhóm ngành khác (`cong_ty.csv`: `Nhom_nganh` 11 nhóm, `Nganh` ICB, `Bo_du_lieu`), cùng quy ước point-in-time và cùng cột như bộ 31 mã (thêm `Nhom_nganh` trong `GOC_ZSCORE.csv`/`kiem_tra.csv`). 903 dòng mã–kỳ sau khi loại 12 dòng không có báo cáo ESG; kỳ 27/12/2026 có 153 mã (SBT thiếu báo cáo 2025). Khác biệt so với bộ 31 mã:
> - **ESGi xếp phân vị trong cùng nhóm ngành** (trọng số chung 0,40E/0,35S/0,25G; trọng số theo ngành chưa chốt). Nhóm F&B cho đúng kết quả bộ 31 mã (đã kiểm tra, lệch ≤ 5·10⁻⁹).
> - **Altman Z″ (1995) cho ngành ICB không sản xuất** (bất động sản, điện, ga/nước, dầu khí, khai thác mỏ, vận tải, bán lẻ, phần mềm, viễn thông, du lịch, dịch vụ y tế; danh sách như `scripts/du_lieu_154_ma/backtest_154.py`): Z″ = 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4″, X4″ = vốn chủ sở hữu / tổng nợ, vốn chủ sở hữu = tổng tài sản − tổng nợ (CSV không có cột vốn chủ riêng); vùng Safe > 2,6 · Distress < 1,1; R_fin nội suy như Z. Quy tắc tạm của nhóm. `kiem_tra.csv` vẫn dùng Z gốc cho mọi mã: build đối chiếu Z gốc (`calculated.altman.zOriginal`), Z″ chưa có bản Python tham chiếu.
> - `data/market_prices_{monthly,weekly}.csv` thay bằng bản 154 mã + VNINDEX (31 cột cũ trùng khớp hoàn toàn).
> - Chưa áp dụng trần tỷ trọng theo ngành và ngưỡng tối thiểu số chỉ tiêu ESG (chờ nhóm chốt).
>
> **Nguồn dữ liệu trước đó (13/12/2026):** `data/du_lieu_31_ma/` – 31 mã F&B tầng 1 (thanh khoản 2025 ≥ 1 tỷ/phiên), 6 kỳ quyết định (1/5/2022 … 1/5/2026 và 27/12/2026), 173 dòng sau khi loại 12 dòng không có báo cáo ESG. Workbook `data/QuantumRegTech_Input_Data_2025_Z.xlsx` chỉ còn cung cấp `Params` (ngưỡng Z, bảng phạt, Rf/MRP), sự kiện OSINT đã duyệt và tên/loại/chiều của 32 chỉ tiêu ESG.
>
> **Quy ước point-in-time:** năm dữ liệu t ↔ ngày ra quyết định 1/5/(t+1); chỉ dùng số liệu công bố trước ngày đó (BCTC năm đã kiểm toán, hoặc 4 quý gần nhất nếu báo cáo năm chưa có; giá, số cổ phiếu, beta tuần 24 tháng đến phiên trước ngày quyết định; ESG của báo cáo năm t). Lợi suất thực tế = giá điều chỉnh từ ngày quyết định đến 12 tháng sau (để trống nếu kỳ chưa kết thúc). Kỳ 2026 là ngày 27/12/2026: 4 quý đến Q3/2026, ESG năm 2025, Rf/MRP tạm lấy năm 2025.
>
> **File trong `data/du_lieu_31_ma/`** (sinh bởi `scripts/du_lieu_31_ma/xuat_du_lieu_web.py`): `GOC_ZSCORE.csv` (16 cột như sheet cũ + `Ngay_quyet_dinh`, `Ngay_gia`, `Ky_BCTC`, `Nam_ESG`), `GOC_RREAL.csv` (+ `Ngay_dau`, `Ngay_cuoi`), `GOC_ESG.csv` (dạng dài: năm, mã, chỉ tiêu, giá trị, trạng thái OK/CAN_XEM/KHONG_THAY, tài liệu, trang, câu trích, cách tính; chỉ ô OK có giá trị), `cong_ty.csv` (tên, sàn, ngành), `kiem_tra.csv` (X1–X5, Z, R_fin, CAPM, ESG tổng do Python tính – mốc đối chiếu). `data/market_prices_{monthly,weekly}.csv` có 31 mã + VNINDEX.
>
> Phần dưới đây mô tả bản workbook 9 mã trước đó; các công thức không đổi.
> Tài liệu phương pháp đi kèm: `docs/Bang_cong_thuc_chi_so_v3.xlsx` (27 chỉ tiêu). Schema JSON ở mục 5 là hợp đồng API.

> Giải thích nguồn và khả năng áp dụng tối đa 80 dòng báo cáo API: [80_TIEU_CHI_API_VA_CONG_THUC_TAI_CHINH.docx](80_TIEU_CHI_API_VA_CONG_THUC_TAI_CHINH.docx).

## 1. Luồng dữ liệu

```
data/QuantumRegTech_Input_Data_2025_Z.xlsx
   │  scripts/build-financial-engine-data.mjs  – tính lại 45 dòng từ GOC_ZSCORE, GOC_RREAL, GOC_ESG, Params, OSINT sheets;
   │                                             đối chiếu dữ liệu có kỳ tương ứng (lệch → build fail)
   ▼
data/generated/financial_engine.json ──► src/lib/financial-engine.ts ──► /portfolio, /financial-engine
   │                                  └─► GET /api/v1/financial-engine (API cho client ngoài)
   │  scripts/build-data.mjs  – lấy năm tài chính mới nhất (2025) và năm ESG mới nhất (2025, gắn trạng thái tạm thời)
   ▼
data/generated/{companies,zscore,esg,osint_events,methodology,esg_indicators,universe_pending}.json
   ├─► src/lib/api.ts ──► UI (/, /stocks, /company, /report)
   └─► backend/ (FastAPI, GENERATED_DATA_DIR)
```

- `npm run data` chạy hai script theo thứ tự trên; tự chạy qua `predev`, `prebuild`, `pretest`. JSON sinh ra không commit.
- **Chỉ đọc ô số gốc** (sheet `GOC_*`, `Params`, `OSINT_Events`; các sự kiện 2025 được lấy từ `OSINT_Ngoai_pham_vi`). Ô công thức của workbook chỉ dùng để đối chiếu – không dùng làm đầu vào.
- Component không import trực tiếp `@data/*` – luôn qua `src/lib/api.ts` (ngoại lệ: route `src/app/api/osint/scan` đọc sự kiện đã duyệt khi FastAPI không chạy).

### Quy trình cập nhật số liệu
1. Nhóm tài chính sửa ô số gốc (chữ xanh dương) trong workbook, mở bằng Excel/LibreOffice và lưu để cập nhật ô đối chiếu.
2. `npm run data && npm test`.
3. Commit file Excel.

## 2. Quy tắc tính (code tất định, khớp workbook)

| Chỉ tiêu | Công thức |
|---|---|
| Vốn hoá (tỷ đồng) | Giá đóng cửa 31/12 (nghìn đồng) × KL cổ phiếu / 1.000.000 |
| X1–X5, Z | Altman 1968 gốc: `Z = 1,2X1 + 1,4X2 + 3,3X3 + 0,6X4 + 1,0X5` (X3 dùng LNTT + chi phí lãi vay) |
| Vùng | SAFE > 2,99 · GREY 1,81–2,99 · DISTRESS < 1,81 (`Params`) |
| R_fin,base | Nội suy tuyến tính Z → [0,10; 0,70] giữa hai ngưỡng |
| P_OSINT | Mức cao nhất của sự kiện `Include = 1` có `Decision_Year = t` → bảng `Params` (0 / 0,05 / 0,10 / 0,20); **không cộng dồn**. Sự kiện năm t tính vào dự báo năm t+1 |
| R_fin,total | R_fin,base + P_OSINT |
| Ri (CAPM) | `Rf + β × MRP`, Rf/MRP theo từng năm dữ liệu (`Params`, `Nguon_Rf_MRP`) |
| R_real | Giá điều chỉnh cuối / đầu năm dự báo − 1 (`GOC_RREAL`) – kết quả lịch sử để đối chiếu, không phải dự báo |
| ESG | Percentile từng chỉ tiêu trong 9 DN (Num N/A bị loại khỏi xếp hạng, Bool N/A = 0), trụ cột = trung bình, `ESG = 0,4E + 0,35S + 0,25G` |

**Sự kiện OSINT:** sự kiện trong `OSINT_Events` (`Include = 1`) đã được nhóm duyệt → dùng thẳng. Sự kiện mới do Firecrawl Agent tìm (`/portfolio` hoặc `/company/[ticker]` → Theo dõi sự kiện xử phạt) chỉ được tính khi người dùng chấp nhận và chọn mức; hiện chỉ áp dụng trong phiên.

**Lưu ý dữ liệu MCM:** workbook giữ bài phản ánh nước thải năm 2022 ở mức 1 (0,05), không phải mức 2 (0,10). Ghi chú nguồn nói chưa có quyết định xử phạt; chỉ tăng lên mức 2 nếu tìm được quyết định. Sự kiện vẫn nằm trong workbook và được tính theo năm quyết định 2022 → dự báo 2023. Vì vậy nó không làm tăng POSINT của năm dữ liệu 2024, và nằm ngoài cửa sổ timeline 36 tháng hiện tại. Không diễn giải việc này là sự kiện đã bị xóa.

**ESGi và tẩy xanh:** ESGi là điểm phân vị của 32 chỉ tiêu ESG trong nhóm 9 doanh nghiệp, không phải chỉ số phát hiện tẩy xanh. Điểm ESG gắn với năm 2025 đang tạm tính từ dữ liệu có nguồn hỗn hợp; xem cảnh báo trong giao diện và `ESG_2025_Nguon`. Workbook chưa có cặp tuyên bố doanh nghiệp ↔ nguồn độc lập đã kiểm chứng; rủi ro tẩy xanh phải hiển thị `TODO`/“chưa đánh giá”. Không gọi giao diện hiện tại là bộ phát hiện NLP/RAG.

## 3. Sheet của workbook

| Sheet | Vai trò |
|---|---|
| `GOC_ZSCORE` | Số gốc năm t: BCTC (tỷ đồng), giá đóng cửa, KL cổ phiếu, β, Rf, MRP |
| `GOC_RREAL` | Giá điều chỉnh đầu/cuối năm dự báo |
| `GOC_ESG` | 32 chỉ tiêu ESG gốc × 9 DN × 2021–2025; 2025 là tạm thời |
| `ESG_2025_Nguon`, `ESG_2025_TongKet`, `ESG_2025_DiemTam` | Sổ nguồn trang PDF, tổng hợp mức độ xác minh và điểm tạm tính của nguồn ESG mới |
| `Params` | Ngưỡng Z, R_min/R_max, bảng điểm phạt, Rf/MRP theo năm |
| `OSINT_Events` | Sự kiện trong phạm vi 2021–2024 (`Include` = người duyệt) |
| `OSINT_Ngoai_pham_vi`, `OSINT_Coverage` | Sự kiện ngoài phạm vi lịch sử cũ; các sự kiện quyết định năm 2025 được dùng cho kỳ rủi ro 2026 |
| `TINH_TONG_HOP`, `ESG_Scores` | Kết quả công thức – **chỉ để đối chiếu** |

## 4. Quy ước giá trị

- `"TODO"` = chưa có số liệu (`Todo<T>` trong `src/lib/types.ts`); UI hiện "—". **Không điền số ước lượng.**
- Tỷ lệ lưu dạng thập phân (0,0835 = 8,35%).
- `osint_events.json`: `date` = năm hoặc tháng quyết định; `active = true` khi sự kiện tính vào năm dữ liệu đang hiển thị.

## 5. Schema JSON (= hợp đồng API)

### `companies.json`
```json
[{ "ticker": "VNM", "name": "CTCP Sữa Việt Nam", "exchange": "HOSE", "subsector": "Sữa", "listed": true,
   "beta": 0.59, "expectedReturn": 0.079946, "realizedReturn": 0.0514, "dataYear": 2024, "forecastYear": 2025 }]
```

### `zscore.json`
```json
{ "VNM": { "model": "Z", "x1": 0.347, "x2": 0.063, "x3": 0.216, "x4": 7.02, "x5": 1.123,
           "z": 6.55, "zone": "safe", "rfinBase": 0.1, "fiscalYear": 2024, "source": "GOC_ZSCORE!A…:P…" } }
```

### `esg.json`
```json
{ "VNM": { "esgScore": 0.600, "pillars": { "E": 0.475, "S": 0.650, "G": 0.730, "transparency": "TODO", "compliance": "TODO" },
           "greenwashingRisk": "TODO", "evidence": [] } }
```

### `osint_events.json`
```json
[{ "id": "wb-PAN-2024-5", "ticker": "PAN", "date": "2024", "dateNote": "QĐ ngày 31/01/2024", "decisionYear": 2024,
   "forecastYear": 2025, "type": "tax", "severity": 2, "penalty": 0.1, "title": "Khai sai thiếu thuế…",
   "source": "Cục Thuế Hà Nội", "url": "https://…", "active": true }]
```
`type`: `"tax" | "environment" | "securities" | "media" | "other"`.

### `financial_engine.json` (`GET /api/v1/financial-engine?data_year=&ticker=`)
45 bản ghi `{ dataYear, forecastYear, ticker, raw, calculated: { altman, osint, returns, esg }, provenance }` + `companies`, `penaltyTable`, `params`, `esgIndicators` (32 chỉ tiêu gốc theo năm). ESG cho hồ sơ tài chính 2025 dùng kỳ 2025 và có trạng thái `provisional`; chưa có lợi suất thực tế đủ năm 2026.

### Cổng 2 (`PrivateAnalysis`)
Kết quả Cổng 2 (`PrivateAnalysis` – `src/lib/types.ts`) = dạng trên + các trường:

```json
{ "source": "document",
  "extraction": { "fileType": "pdf", "pages": 2, "processedPages": 2, "ocrPages": [1, 2], "unit": "VND",
                  "fields": [{ "key": "TA", "label": "Tổng cộng tài sản", "code": "270", "value": 1457563223991,
                               "page": 1, "source": "ocr", "line": "TỔNG CỘNG TÀI SẢN 270 1.457.563.223.991 1.360.910.452.122" }],
                  "warnings": [] },
  "deletedAt": "2026-09-27T03:20:00.000Z" }
```
- `source`: `"document"` = số liệu trích từ tệp PDF tải lên (Cổng 2 hiện chỉ nhận PDF; không còn kết quả mẫu).
- `extraction.fields`: 9 chỉ tiêu `CA` (100) · `TA` (270) · `CL` (310) · `TL` (300) · `EQ` (400) · `RE` (421) · `Revenue` (10) · `PBT` (50) · `Interest` (23); `value = null` nếu không tìm thấy.
- `deletedAt`: thời điểm kết thúc xử lý phía giao diện. Trình duyệt bỏ tham chiếu tệp sau khi xử lý; trường này **không chứng minh** dữ liệu đã bị xoá khỏi bộ nhớ, log, cache hoặc hạ tầng của nhà cung cấp. Không gọi đây là cam kết Zero-Retention toàn hệ thống.

### Cổng 2 – từ PDF đến Z'

| Chỉ tiêu Z' | Công thức (mã số B01-DN / B02-DN) |
|---|---|
| X1 | (Tài sản ngắn hạn 100 − Nợ ngắn hạn 310) / Tổng tài sản 270 |
| X2 | LNST chưa phân phối 421 / Tổng tài sản 270 |
| X3 | (Tổng LN kế toán trước thuế 50 + Chi phí lãi vay 23) / Tổng tài sản 270 |
| X4 | Vốn chủ sở hữu **sổ sách** 400 / Nợ phải trả 300 (DN chưa niêm yết không có vốn hoá) |
| X5 | Doanh thu thuần 10 / Tổng tài sản 270 |

`Z' = 0,717X1 + 0,847X2 + 3,107X3 + 0,420X4 + 0,998X5`; vùng theo ngưỡng Z'; RFin,Base theo vùng (Safe 0,10 · Distress 0,70 · Grey chưa quy định → "—"). POSINT, ESG của DN tải lên: "TODO" (chưa tự động). Code: `src/lib/ocr/` (`extract-pdf.ts`, `parse-financials.ts`, `zprime.ts`).

### `esg_indicators.json` (chỉ tiêu ESG công bố, năm dữ liệu mới nhất)
```json
{ "year": 2025, "source": "data/QuantumRegTech_Input_Data_2025_Z.xlsx – GOC_ESG 2025",
  "status": "provisional", "qualityNote": "Cần xác minh một phần giá trị trích xuất",
  "indicators": [{ "code": "E_09", "pillar": "E", "name": "Tỷ lệ năng lượng tái tạo (%)", "type": "number",
                   "polarity": 1, "use": true, "sizeDependent": false }],
  "values": { "VNM": { "E_09": 33.03 }, "IDP": { "E_09": null } } }
```
`null` = chưa công bố. `sizeDependent` (E_01, E_06, E_08, S_01, S_09 – số tuyệt đối): workbook vẫn xếp hạng trực tiếp khi tính điểm, UI không xếp hạng các chỉ tiêu này giữa các DN.

### `methodology.json`
`{ dataYear, forecastYear, riskFree, equityRiskPremium, capm, altman, altmanZones, posintTiers, penaltyTable, dataSource, … }`.

## 6. Còn thiếu & cần nhóm quyết định

- **Tối ưu danh mục:** API `/api/v1/portfolio/optimize` dùng `data/market_prices_weekly.csv` để ước lượng covariance từ lợi suất tuần trong 24 tháng kết thúc trước ngày ra quyết định của kỳ (cùng cửa sổ với beta), co rút Ledoit-Wolf và chạy Markowitz + ESG bằng SLSQP, tỷ trọng mỗi mã 0%–40% (như backtest); γ, δ trong khoảng 0–1. Năm dữ liệu 2025 dùng ESG kỳ 2025 tạm tính và Rf 4% theo lãi suất trúng thầu TPCP 10 năm trong workbook (chưa phải yield thứ cấp); phản hồi có cảnh báo chất lượng ESG. API cũng hỗ trợ `method="qubo"` (mặc định vẫn là Markowitz): lọc tối đa `candidate_limit` mã theo điểm aᵢ, chọn đúng K mã tỷ trọng đều 1/K, giải bằng vét cạn / simulated annealing / QAOA mô phỏng vector trạng thái trên CPU (không phải phần cứng lượng tử thật) — xem `docs/QUBO.md`. Kết quả lịch sử được lưu trong báo cáo đánh giá riêng.
- **Đường tăng trưởng 2026 YTD:** `/portfolio` đọc giá ngày đã điều chỉnh từ `GET /api/v1/data/prices/daily`, vẽ mô phỏng buy-and-hold theo tỷ trọng hiện tại và VN-Index. Đây không phải lợi nhuận tài khoản thật; cần bấm đồng bộ giá ở `/stocks` và gắn persistent volume cho `MARKET_PRICE_DAILY_PATH` trên host có filesystem tạm.
- **Kịch bản Baseline / ESG-aware** và **mẫu Cổng 2 (TH)** của workbook cũ không còn nguồn → đã bỏ khỏi UI.
- **Điểm tẩy xanh, Minh bạch, Tuân thủ**: workbook mới không có → `TODO`.
- Danh sách số liệu cần nhóm tài chính kiểm lại: xem báo cáo rà soát workbook trong lịch sử trao đổi / `docs/DEMO_STATUS.md`.
