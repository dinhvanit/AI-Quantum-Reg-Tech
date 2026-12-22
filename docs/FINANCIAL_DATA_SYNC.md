# Đồng bộ dữ liệu tài chính

Trang **Danh sách mã** có nút **Cập nhật dữ liệu** để tải dữ liệu mới nhất. Luồng mặc định vẫn là VNDirect → Simplize fallback khi bấm nút; ngoài ra tool crawl ở máy local có thể ghi vào PostgreSQL và production sẽ đọc snapshot mới nhất từ DB (hoặc file fallback).

## Nguồn và dữ liệu

- Giá đóng cửa đã điều chỉnh và VN-Index: VNDirect Finfo API (`stock_prices`, `vnmarket_prices`). Đồng bộ toàn bộ chuỗi từ 2018-11 để cập nhật file giá tháng dùng cho covariance.
- Báo cáo tài chính: VNDirect Finfo API (`financial_statements`). Giao diện lưu kỳ báo cáo mới nhất và tối đa 80 dòng chỉ tiêu do API trả về cho mỗi mã (số thực tế có thể ít hơn; đây không phải danh mục 80 trường cố định). Giao diện hiển thị mã nguồn khi API cung cấp, giá trị, đơn vị và mô tả từ glossary cho các dòng phổ biến; dòng chưa map được gắn hướng dẫn cần xác nhận.
- Giá lịch sử ngày: cùng lần đồng bộ, lưu giá `adClose` từng phiên của các mã trong universe và giá đóng cửa VN-Index. Khi bật DB, dữ liệu nằm trong `market_data.market_prices_daily`; khi không bật DB, ghi `data/market_prices_daily.csv`. `GET /api/v1/data/prices/daily?tickers=VNM,MCH&start=2025-12-01` đọc từ DB trước, fallback file, cho biểu đồ tăng trưởng danh mục.
- Thời điểm đồng bộ, ngày giá, kỳ báo cáo và lỗi từng mã được lưu trong `market_data.market_snapshots` (DB) và vẫn ghi `data/latest_financial_data.json` làm fallback.

Khi bật DB (`DATABASE_URL`, hoặc `MARKET_DATABASE_URL` nếu muốn override), các dòng báo cáo được ghi vào bảng chuẩn hoá `market_data.financial_statement_periods` + `market_data.financial_statement_items` và đọc lại từ DB để hiển thị. Chúng chưa được ánh xạ vào Altman Z, CAPM, ESG hay hàm mục tiêu tối ưu; bộ tối ưu vẫn dùng dữ liệu workbook và chuỗi giá tuần (từ DB nếu có).

Các endpoint này đang được dùng như API công khai, không cần API key trong bộ kết nối này; chúng không phải cam kết SLA hay API thương mại có bảo đảm. Hãy xác nhận điều khoản với nhà cung cấp trước khi phân phối sản phẩm thương mại hoặc tải dữ liệu với tần suất lớn. API có thể đổi cấu trúc hoặc giới hạn yêu cầu.

## Cập nhật và lưu trữ

Đồng bộ được người dùng khởi chạy thủ công để tránh gọi nguồn theo mỗi lượt xem trang. Giá chỉ được ghi khi đủ chuỗi của các mã trong universe và VN-Index; thao tác ghi file dùng file tạm rồi thay thế nguyên tử, còn DB ghi trong một transaction. Nếu báo cáo một mã lỗi, báo cáo lưu thành công trước đó được giữ lại và lỗi được hiển thị riêng.

### Chế độ DB (khuyến nghị cho bản deploy)

Local crawl ghi vào PostgreSQL/Neon; backend deploy đọc DB (và có thể ghi DB khi người dùng bấm **Cập nhật dữ liệu** nếu DB được cấu hình). Các bảng nằm trong schema `market_data` (migration [`database/migrations/002_market_data.sql`](../database/migrations/002_market_data.sql)):

| Bảng | Nội dung |
|---|---|
| `market_prices_daily` | Giá điều chỉnh từng ngày cho từng mã + VN-Index, có `source`/`fetched_at` |
| `market_prices_weekly` | Giá phiên cuối tuần dùng cho covariance của optimizer |
| `market_prices_monthly` | Giá cuối tháng dùng cho RAG/chatbot |
| `market_snapshots` | Metadata của lần đồng bộ gần nhất: `provider`, `fetchedAt`, `priceThrough`, `priceSources`, lỗi, ghi chú |
| `financial_statement_periods` | Kỳ BCTC mới nhất của từng mã, ngày công bố, nguồn, `record_count` |
| `financial_statement_items` | Từng dòng chỉ tiêu (tối đa 80 dòng/kỳ, không phải 80 cột cố định), giữ thứ tự và giá trị gốc |
| `sync_runs` | Lịch sử thành công/thất bại để kiểm toán |

Cấu hình backend (cả máy local ghi và Render đọc):

```env
DATABASE_URL=postgresql://USER:PASSWORD@HOST/DB?sslmode=require
MARKET_DB_SCHEMA=market_data
ALLOW_REMOTE_DATA_REFRESH=true
```

Backend ưu tiên `MARKET_DATABASE_URL` nếu có; nếu không đặt thì dùng chung `DATABASE_URL` (cùng Neon với Auth.js, schema riêng `market_data`) để Render không cần thêm biến mới. Nếu muốn tách quyền/DB riêng, đặt `MARKET_DATABASE_URL` sang connection string khác. Lưu ý dùng chung URL nghĩa là backend có cùng quyền với role Auth.js; schema `market_data` tách bảng nhưng không tách quyền DB.

Tạo/kiểm tra schema:

```bash
psql "$DATABASE_URL" -f database/migrations/002_market_data.sql
# hoặc tự động hoá:
cd backend && .venv/bin/python -m app.sync_cli --schema-only
```

Cập nhật dữ liệu từ máy local:

```bash
export DATABASE_URL='postgresql://...'   # hoặc đặt trong backend/.env / .env.local
npm run sync:data          # gọi VNDirect, ghi cả file local và DB
npm run sync:data:import   # nếu tool crawl của bạn chỉ ghi CSV/JSON: nhập file có sẵn vào DB, không gọi VNDirect
```

`npm run sync:data` ghi:
- giá ngày/tuần/tháng vào DB (upsert toàn bộ lịch sử giá đã điều chỉnh),
- snapshot metadata vào `market_snapshots`,
- tối đa 80 chỉ tiêu BCTC cho từng mã vào `financial_statement_periods/items`,
- vẫn giữ file `data/market_prices_*.csv` và `data/latest_financial_data.json` làm fallback.

Backend đọc snapshot mới nhất giữa **DB (`DATABASE_URL`/`MARKET_DATABASE_URL`) và file CSV/JSON** (DB thắng khi cùng thời điểm; DB lỗi/trống thì dùng file). `GET /api/v1/data/latest` trả thêm `storage: "database" | "file"` và `canRefresh`. Luồng VNDirect → Simplize vẫn bật mặc định (`ALLOW_REMOTE_DATA_REFRESH=true`) kể cả khi có DB; nút “Cập nhật dữ liệu” gọi refresh và ghi cả file lẫn DB nếu DB được cấu hình. Chỉ đặt `ALLOW_REMOTE_DATA_REFRESH=false` nếu muốn khóa cập nhật từ web (khi đó `POST /api/v1/data/refresh` trả `409` và UI chuyển sang nút “Đồng bộ từ tool local” disabled).

Vận hành local:
- Chạy `npm run sync:data` bằng cron/Task Scheduler sau giờ đóng cửa (ví dụ 15:30 các ngày làm việc).
- Nếu máy không chạy, DB giữ snapshot cuối cùng; UI vẫn hiển thị `fetchedAt` để biết dữ liệu cũ.
- Khi quét lỗi, `sync_runs` ghi `failed`; dữ liệu tốt trước đó trong DB không bị xoá.
- Với dữ liệu giá đã điều chỉnh, nên upsert lại toàn bộ lịch sử thay vì chỉ thêm ngày mới, vì cổ tức/chia tách có thể làm thay đổi `adClose` quá khứ.

### Chế độ file (fallback/local)

Khi cả `DATABASE_URL` và `MARKET_DATABASE_URL` trống (hoặc đặt `MARKET_DATABASE_URL=""` để tắt DB mode), hệ thống giữ hành vi cũ: lưu `data/market_prices_monthly.csv`, `data/market_prices_weekly.csv`, `data/market_prices_daily.csv` và `data/latest_financial_data.json`. Khi triển khai trên máy chủ có filesystem tạm, gắn volume bền vững và đặt:

```env
MARKET_PRICE_PATH=/var/data/market_prices_monthly.csv
MARKET_PRICE_DAILY_PATH=/var/data/market_prices_daily.csv
MARKET_PRICE_WEEKLY_PATH=/var/data/market_prices_weekly.csv
LATEST_FINANCIAL_DATA_PATH=/var/data/latest_financial_data.json
```

Biểu đồ danh mục dùng trọng số hiện tại theo mô hình buy-and-hold từ phiên cuối năm 2025, so sánh với VN-Index và ghi rõ đây là mô phỏng, không phải lãi/lỗ tài khoản thật.

Điểm Altman Z, CAPM và ESG vẫn được tính từ workbook đã kiểm tra. Báo cáo mới tải được hiển thị riêng; 80 dòng báo cáo chưa được ánh xạ vào điểm cho tới khi chuẩn hoá và đối chiếu mã dòng VAS.

## VNDirect chặn IP máy chủ cloud (HTTP 403)

Từ 19/12/2026, gọi API VNDirect từ backend trên Render trả **403 Forbidden** cho mọi mã (gọi cùng URL, cùng header từ máy cá nhân vẫn trả 200), tức VNDirect chặn theo IP của máy chủ cloud. Nút **Cập nhật dữ liệu** khi đó báo rõ lý do (HTTP 503, `blockedByProvider: true`) và giữ nguyên dữ liệu cũ.

Cách cập nhật dữ liệu cho bản deploy:

```bash
# Cách khuyến nghị: ghi DB từ máy local, production chỉ đọc
export DATABASE_URL='postgresql://...'
npm run sync:data
# hoặc nếu tool crawl đã ghi sẵn file local:
npm run sync:data:import
```

Sau khi ghi DB, không cần commit file dữ liệu hay redeploy backend để cập nhật giá/BCTC. Một số trang Next.js prerender lúc build có thể vẫn cần revalidate/redeploy để hiển thị dữ liệu mới ở phần server-rendered; các API/biểu đồ đọc DB sẽ cập nhật ngay.

Nếu chưa cấu hình DB, vẫn có thể dùng cách cũ: chạy `npm run sync:data`, commit `data/market_prices_*.csv` + `data/latest_financial_data.json`, rồi deploy lại. `data/market_prices_daily.csv` và `data/latest_financial_data.json` được chép vào image backend khi có.

## Nguồn giá dự phòng: Simplize

Khi VNDirect không trả giá cho một mã (vd. 403 vì chặn IP máy chủ), backend tự lấy giá đóng cửa điều chỉnh theo ngày từ endpoint công khai của Simplize (`api.simplize.vn/api/historical/prices/ohlcv`, không cần đăng nhập; cổ phiếu quy về nghìn đồng, VN-Index giữ điểm). `latest_financial_data.json` ghi nguồn của từng mã trong `priceSources` và danh sách mã dùng dự phòng trong `priceFallback`; trang Danh sách mã hiển thị số mã lấy giá dự phòng.

- Báo cáo tài chính của Simplize cần đăng nhập nên **không** dùng; BCTC giữ bản VNDirect đã đồng bộ trước đó (hoặc cập nhật bằng `npm run sync:data`).
- Đối chiếu ngày 19/12/2026: HPG, VHM, FPT lệch < 0,15% so với giá điều chỉnh VNDirect, VN-Index khớp tuyệt đối; VNM thấp hơn đều khoảng 2,3–2,8% do cách điều chỉnh cổ tức khác nhau (lợi suất trong cùng chuỗi vẫn nhất quán).
- Đây cũng là API không chính thức: không cam kết ổn định, chưa xác minh Simplize có chặn IP máy chủ cloud hay không. Nếu cả hai nguồn đều lỗi, nút Cập nhật dữ liệu báo 503 và giữ dữ liệu cũ.
