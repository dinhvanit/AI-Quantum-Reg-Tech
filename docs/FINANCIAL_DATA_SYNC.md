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

Mặc định đường dẫn lưu là `data/market_prices_monthly.csv`, `data/market_prices_daily.csv` và `data/latest_financial_data.json`. Khi triển khai trên máy chủ có filesystem tạm, gắn volume bền vững và đặt:

```env
MARKET_PRICE_PATH=/var/data/market_prices_monthly.csv
MARKET_PRICE_DAILY_PATH=/var/data/market_prices_daily.csv
LATEST_FINANCIAL_DATA_PATH=/var/data/latest_financial_data.json
```

Biểu đồ danh mục dùng trọng số hiện tại theo mô hình buy-and-hold từ phiên cuối năm 2025, so sánh với VN-Index và ghi rõ đây là mô phỏng, không phải lãi/lỗ tài khoản thật. Cần chạy đồng bộ sau triển khai để có dữ liệu ngày; file nằm trên filesystem và cần volume bền vững trên host có đĩa tạm.

Điểm Altman Z, CAPM và ESG vẫn được tính từ workbook đã kiểm tra. Báo cáo mới tải được hiển thị riêng; 80 dòng báo cáo chưa được ánh xạ vào điểm cho tới khi chuẩn hóa và đối chiếu mã dòng VAS.
