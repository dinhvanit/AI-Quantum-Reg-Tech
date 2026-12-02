# ESG 2025, dữ liệu đồng bộ và lợi suất 2026 YTD

## ESG 2025 đã nạp vào hệ thống

Nguồn mới `data/ESG_2025_GOC_DU_LIEU.xlsx` được nhập vào workbook chính `data/QuantumRegTech_Input_Data_2025_Z.xlsx`:

- `GOC_ESG`: block năm 2025 gồm 32 mã chỉ tiêu cho VNM, MCH, MCM, SBT, QNS, KDC, PAN, IDP và SAB.
- `ESG_2025_Nguon`: trang nguồn PDF và thông tin trích xuất.
- `ESG_2025_TongKet`: tổng hợp số ô trích trực tiếp, tính từ báo cáo, nhận diện Bool và N/A.
- `ESG_2025_DiemTam`: bảng điểm tạm của file nguồn; giữ để tham khảo, không dùng làm số đối chiếu chính thức.

Các cột Excel dùng quy ước `Num` (giá trị số), `Bool` (1 = có, 0 = không), `(+)/(-)` (chiều tốt/xấu). N/A ở chỉ tiêu số bị loại khỏi phép xếp hạng; N/A ở Bool được tính như 0 theo quy ước đang chạy. Điểm mỗi chỉ tiêu là phân vị trong 9 doanh nghiệp; điểm trụ cột là trung bình chỉ tiêu, trọng số E/S/G lần lượt 40%/35%/25%.

**Trạng thái chất lượng:** nguồn 2025 là tạm thời. File ghi rõ có số lấy trực tiếp từ báo cáo, số tính từ số liệu báo cáo, và Bool tự nhận diện từ khóa cần người đọc xác nhận. SBT chưa có báo cáo năm 2025; một số Bool được giữ theo chuỗi ổn định 2021–2024, các chỉ tiêu số còn thiếu để N/A. Có hai điểm cần đối soát: (1) `TONG_KET` nguồn báo SBT có 23/32 chỉ tiêu, nhưng đếm các giá trị số thực trong 32 dòng gốc chỉ được 20/32; workbook chính tính coverage từ dữ liệu gốc và cũng ghi 20 cho SBT; (2) điểm engine tính khác sheet `ESG_2025_DIEM_TAM` nguồn khoảng 0,056–0,079 điểm trên thang 0–1 ở cả 9 công ty. Phương pháp chấm 2025 cần được xác nhận trước khi coi kết quả là chính thức. Vì điểm engine đang được đưa vào tối ưu ESG-aware cho năm dữ liệu 2025, API và giao diện hiển thị cảnh báo.

## Ý nghĩa 32 chỉ tiêu ESG

| Trụ cột | Mã | Chỉ tiêu |
|---|---|---|
| E – Môi trường | E_01 | Tổng phát thải khí nhà kính Scope 1 và 2 (tấn CO2e) |
| E | E_02 | Cường độ phát thải trên doanh thu |
| E | E_03 | Chính sách hoặc cam kết giảm phát thải / Net Zero |
| E | E_04 | Chứng nhận trung hòa carbon PAS 2060 |
| E | E_05 | Hệ thống quản lý môi trường ISO 14001 |
| E | E_06 | Tổng lượng nước tiêu thụ |
| E | E_07 | Tỷ lệ nước tái sử dụng hoặc tuần hoàn |
| E | E_08 | Tổng năng lượng tiêu thụ |
| E | E_09 | Tỷ lệ năng lượng tái tạo |
| E | E_10 | Chính sách quản lý chất thải hoặc bao bì nhựa |
| E | E_11 | Có chi đầu tư cho R&D hoặc công nghệ xanh (Bool, không phải số tiền) |
| E | E_12 | Sản phẩm đạt chuẩn Organic/Green |
| S – Xã hội | S_01 | Tổng số nhân viên |
| S | S_02 | Tỷ lệ nữ trong quản lý cấp cao hoặc ban điều hành |
| S | S_03 | Số giờ đào tạo trung bình mỗi nhân viên |
| S | S_04 | Công bố tỷ lệ thôi việc |
| S | S_05 | Hoạt động, chính sách, chi phí và tuân thủ an toàn lao động |
| S | S_06 | Công bố tai nạn lao động |
| S | S_07 | Chính sách sức khỏe nghề nghiệp ISO 45001 |
| S | S_08 | Chương trình cộng đồng chiến lược |
| S | S_09 | Ngân sách đóng góp xã hội |
| S | S_10 | Chính sách chống lao động trẻ em hoặc cưỡng bức |
| S | S_11 | Chính sách đa dạng và bình đẳng (D&I) |
| S | S_12 | Chứng nhận an toàn thực phẩm FSSC 22000/HACCP/ISO 22000 |
| S | S_13 | Bảo mật thông tin khách hàng hoặc an ninh mạng |
| G – Quản trị | G_01 | Quy mô Hội đồng quản trị |
| G | G_02 | Tỷ lệ thành viên Hội đồng quản trị độc lập |
| G | G_03 | Tách biệt vai trò Chủ tịch và Tổng giám đốc |
| G | G_04 | Tỷ lệ nữ trong Hội đồng quản trị |
| G | G_05 | Tiểu ban hoặc bộ phận phát triển bền vững trực thuộc HĐQT/Ban điều hành |
| G | G_06 | Báo cáo phát triển bền vững có đảm bảo độc lập |
| G | G_07 | Công bố báo cáo tài chính theo IFRS |

## Dữ liệu hệ thống lấy từ đâu?

| Luồng | Nguồn | Hiện dùng vào đâu |
|---|---|---|
| ESG lịch sử và 2025 | Workbook do nhóm tổng hợp từ báo cáo thường niên, phát triển bền vững, BCTC; nguồn trang PDF nằm trong sheet nguồn | Điểm ESG và mức độ công bố; block 2025 có trạng thái tạm thời |
| Giá cổ phiếu và VN-Index | VNDirect Finfo API: `stock_prices` dùng `adClose`, `vnmarket_prices` dùng giá đóng cửa VN-Index | Giá mới nhất hiển thị; chuỗi tháng trong `market_prices_monthly.csv` dùng ước lượng covariance của bộ tối ưu |
| Báo cáo tài chính đồng bộ | VNDirect Finfo API: `financial_statements` | Bảng dữ liệu mới nhất; mỗi mã giữ tối đa 80 dòng API trả về, không phải 80 trường chuẩn hóa cố định |
| OSINT sự kiện | Firecrawl Agent tìm ứng viên từ nguồn công khai; có thể đọc lại URL bằng Firecrawl và dùng Jina Reader dự phòng khi bật cấu hình; mô hình ngôn ngữ chỉ hỗ trợ phân loại | Sự kiện mới cần reviewer duyệt. Sự kiện trong workbook đã duyệt được dùng theo bảng phạt; OSINT không phải nguồn giá cổ phiếu |

Các dòng tối đa 80 là nhãn/giá trị/đơn vị trong kỳ báo cáo mới nhất do API trả về. Số lượng và tên trường thay đổi theo phản hồi từng mã/kỳ; không tồn tại một danh sách 80 chỉ tiêu cố định để mô tả như bộ ESG. Code khử trùng theo nhãn rồi cắt tối đa 80 (`financial_data_sync.py`). Snapshot lưu ở `data/latest_financial_data.json`, giá tháng ở `data/market_prices_monthly.csv`; hai luồng này hiện không ghi các chỉ tiêu báo cáo vào cơ sở dữ liệu. Các dòng báo cáo chỉ hiển thị, chưa được ánh xạ vào Altman, CAPM, ESG hoặc hàm mục tiêu tối ưu. Chuỗi giá tháng có ảnh hưởng đến covariance/rủi ro của danh mục.

## Kế hoạch biểu đồ lợi suất từ đầu 2026 đến ngày cập nhật

Hệ thống hiện đã có biểu đồ **lợi suất mô phỏng** YTD trong `/portfolio`: dùng giá điều chỉnh hằng ngày đồng bộ từ VNDirect, tỷ trọng đang chọn và đối chiếu VN-Index. Bộ đồng bộ lưu chuỗi ngày vào `market_prices_daily.csv`; người dùng cần bấm **Cập nhật dữ liệu** ở trang Danh sách mã sau deploy. Đây chưa phải “danh mục của tôi lãi X%” theo tài khoản thật vì chưa có sổ giao dịch/nắm giữ và dòng tiền.

1. **Lợi suất thực của tài khoản** cần bổ sung sổ nắm giữ/giao dịch, nạp/rút, mua/bán và cổ tức. Không trộn lợi nhuận thực với mô phỏng hiện tại.
2. **Đo lường mô phỏng:** `R_t = V_t / V_0 - 1`. Biểu đồ đang giả lập mua tại phiên cuối 2025 theo trọng số hiện tại, giữ số cổ phiếu cố định (buy-and-hold), không tính phí/thuế; benchmark là VN-Index giá đóng cửa.
3. **Đối soát corporate actions:** xác nhận dữ liệu `adClose` bao phủ đúng cổ tức/chia tách và kiểm tra phiên thiếu trước khi dùng cho báo cáo chính thức. SSI FastConnect có API OHLC ngày nhưng tài liệu endpoint OHLC mô tả giá thô; cần dữ liệu sự kiện doanh nghiệp/hệ số điều chỉnh hoặc nguồn đã điều chỉnh.
4. **Tránh look-ahead:** trọng số tối ưu hôm nay được áp ngược về đầu năm nên đây là mô phỏng hồi cứu, không phải lợi nhuận người dùng đã kiếm được. Muốn báo cáo hiệu quả chiến lược, cần backtest walk-forward chỉ sử dụng thông tin có tại từng thời điểm.

SSI API là lựa chọn thay thế có xác thực/điều khoản riêng; tài liệu chính thức liệt kê [DailyOhlc/DailyIndex](https://guide.ssi.com.vn/ssi-products/fastconnect-data/api-specs) và quy trình đăng ký, token, môi trường tại [SSI Developer Portal](https://developers.ssi.com.vn/en/docs/getting-started/terms-and-environments). Cần kiểm tra quyền truy cập và điều khoản trước khi chuyển nguồn. Nguồn dữ liệu sản xuất phải có điều chỉnh corporate action được xác minh, nếu không biểu đồ chỉ được gắn nhãn biến động giá thô.
