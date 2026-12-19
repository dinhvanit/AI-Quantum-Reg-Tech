# Đồng bộ dữ liệu tài chính

Trang **Danh sách mã** có nút **Cập nhật dữ liệu** để tải dữ liệu mới nhất cho 9 mã đang có dữ liệu phân tích.

## Nguồn và dữ liệu

- Giá đóng cửa đã điều chỉnh và VN-Index: VNDirect Finfo API (`stock_prices`, `vnmarket_prices`). Đồng bộ toàn bộ chuỗi từ 2018-11 để cập nhật file giá tháng dùng cho covariance.
- Báo cáo tài chính: VNDirect Finfo API (`financial_statements`). Giao diện lưu kỳ báo cáo mới nhất và tối đa 80 dòng chỉ tiêu do API trả về cho mỗi mã (số thực tế có thể ít hơn; đây không phải danh mục 80 trường cố định). Giao diện hiển thị mã nguồn khi API cung cấp, giá trị, đơn vị và mô tả từ glossary cho các dòng phổ biến; dòng chưa map được gắn hướng dẫn cần xác nhận.
- Giá lịch sử ngày: cùng lần đồng bộ, lưu giá `adClose` từng phiên của 9 mã và giá đóng cửa VN-Index vào `data/market_prices_daily.csv`. `GET /api/v1/data/prices/daily?tickers=VNM,MCH&start=2025-12-01` đọc chuỗi này cho biểu đồ tăng trưởng danh mục.
- Thời điểm đồng bộ, ngày giá, kỳ báo cáo và lỗi từng mã được lưu trong `data/latest_financial_data.json`.

Các dòng báo cáo này là bản chụp JSON trên filesystem, không được ghi vào cơ sở dữ liệu quan hệ. Chúng chỉ hiển thị ở bảng đồng bộ; chưa ánh xạ vào Altman Z, CAPM, ESG hay bộ tối ưu. Bộ tối ưu dùng dữ liệu workbook và chuỗi giá tháng riêng.

Các endpoint này đang được dùng như API công khai, không cần API key trong bộ kết nối này; chúng không phải cam kết SLA hay API thương mại có bảo đảm. Hãy xác nhận điều khoản với nhà cung cấp trước khi phân phối sản phẩm thương mại hoặc tải dữ liệu với tần suất lớn. API có thể đổi cấu trúc hoặc giới hạn yêu cầu.

## Cập nhật và lưu trữ

Đồng bộ được người dùng khởi chạy thủ công để tránh gọi nguồn theo mỗi lượt xem trang. Giá chỉ được ghi khi đủ chuỗi của 9 mã và VN-Index; thao tác ghi dùng file tạm rồi thay thế nguyên tử. Nếu báo cáo một mã lỗi, báo cáo lưu thành công trước đó được giữ lại và lỗi được hiển thị riêng.

Mặc định đường dẫn lưu là `data/market_prices_monthly.csv`, `data/market_prices_weekly.csv`, `data/market_prices_daily.csv` và `data/latest_financial_data.json`. File giá tuần được dựng lại toàn bộ từ lịch sử vừa tải (phiên cuối mỗi tuần; tuần vắt qua năm mới được tách để giữ phiên 31/12; bỏ tuần chưa kết thúc) và là đầu vào hiệp phương sai của bộ tối ưu. Khi triển khai trên máy chủ có filesystem tạm, gắn volume bền vững và đặt:

```env
MARKET_PRICE_PATH=/var/data/market_prices_monthly.csv
MARKET_PRICE_DAILY_PATH=/var/data/market_prices_daily.csv
MARKET_PRICE_WEEKLY_PATH=/var/data/market_prices_weekly.csv
LATEST_FINANCIAL_DATA_PATH=/var/data/latest_financial_data.json
```

Biểu đồ danh mục dùng trọng số hiện tại theo mô hình buy-and-hold từ phiên cuối năm 2025, so sánh với VN-Index và ghi rõ đây là mô phỏng, không phải lãi/lỗ tài khoản thật. Cần chạy đồng bộ sau triển khai để có dữ liệu ngày; file nằm trên filesystem và cần volume bền vững trên host có đĩa tạm.

Điểm Altman Z, CAPM và ESG vẫn được tính từ workbook đã kiểm tra. Báo cáo mới tải được hiển thị riêng; 80 dòng báo cáo chưa được ánh xạ vào điểm cho tới khi chuẩn hóa và đối chiếu mã dòng VAS.

## VNDirect chặn IP máy chủ cloud (HTTP 403)

Từ 19/12/2026, gọi API VNDirect từ backend trên Render trả **403 Forbidden** cho mọi mã (gọi cùng URL, cùng header từ máy cá nhân vẫn trả 200), tức VNDirect chặn theo IP của máy chủ cloud. Nút **Cập nhật dữ liệu** khi đó báo rõ lý do (HTTP 503, `blockedByProvider: true`) và giữ nguyên dữ liệu cũ.

Cách cập nhật dữ liệu cho bản deploy:

```bash
npm run sync:data      # chạy ở máy cá nhân, sau khi đã cài backend/.venv
git add data/market_prices_monthly.csv data/market_prices_weekly.csv data/market_prices_daily.csv data/latest_financial_data.json
git commit -m "Cập nhật giá và BCTC từ VNDirect" && git push   # Render build lại image có dữ liệu mới
```

`data/market_prices_daily.csv` và `data/latest_financial_data.json` không còn bị gitignore và được chép vào image backend khi có. Lưu ý: giá tuần mới sẽ thay đổi hiệp phương sai của kỳ đang mở (27/12/2026) trong bộ tối ưu danh mục.

## Nguồn giá dự phòng: Simplize

Khi VNDirect không trả giá cho một mã (vd. 403 vì chặn IP máy chủ), backend tự lấy giá đóng cửa điều chỉnh theo ngày từ endpoint công khai của Simplize (`api.simplize.vn/api/historical/prices/ohlcv`, không cần đăng nhập; cổ phiếu quy về nghìn đồng, VN-Index giữ điểm). `latest_financial_data.json` ghi nguồn của từng mã trong `priceSources` và danh sách mã dùng dự phòng trong `priceFallback`; trang Danh sách mã hiển thị số mã lấy giá dự phòng.

- Báo cáo tài chính của Simplize cần đăng nhập nên **không** dùng; BCTC giữ bản VNDirect đã đồng bộ trước đó (hoặc cập nhật bằng `npm run sync:data`).
- Đối chiếu ngày 19/12/2026: HPG, VHM, FPT lệch < 0,15% so với giá điều chỉnh VNDirect, VN-Index khớp tuyệt đối; VNM thấp hơn đều khoảng 2,3–2,8% do cách điều chỉnh cổ tức khác nhau (lợi suất trong cùng chuỗi vẫn nhất quán).
- Đây cũng là API không chính thức: không cam kết ổn định, chưa xác minh Simplize có chặn IP máy chủ cloud hay không. Nếu cả hai nguồn đều lỗi, nút Cập nhật dữ liệu báo 503 và giữ dữ liệu cũ.
