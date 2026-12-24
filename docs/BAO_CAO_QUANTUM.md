# QuantumRegTech | Tối ưu danh mục cổ phiếu bằng QAOA và SLSQP

**AI-Quantum Challenge 2026 · Đội AQ2026-205 · Báo cáo nghiên cứu và kiểm chứng kỹ thuật**

Ngày lập 22/12/2026 · Mã nguồn ứng dụng [b259c04](https://github.com/dinhvanit/AI-Quantum-Reg-Tech/tree/b259c04) · Phạm vi thực nghiệm gồm sáu cổ phiếu, chọn đúng ba.

> **Phát hiện chính.** Khi chia đều vốn, nhóm VNM–SAB–QNS đứng đầu. Khi cho phép điều chỉnh tỷ trọng, nhóm VNM–SAB–PAN vượt lên. Kết quả này giải thích vì sao bộ giải lượng tử nên chuyển nhiều phương án cho bước phân bổ vốn. Nhóm đã kiểm tra kết luận bằng cách tính đủ 20 tổ hợp của kỳ 2025.

**Trạng thái bằng chứng.** Web thực thi trên CPU. Thí nghiệm gồm mô phỏng vector trạng thái, lấy mẫu bằng Qiskit, đối chiếu với hai phương pháp cổ điển và biên dịch thử trên FakeSherbrooke. Chưa có kết quả đo trên bộ xử lý lượng tử thật (QPU). Các con số dưới đây đo chất lượng nghiệm của mô hình, không dự báo lợi nhuận đầu tư.

| Câu hỏi của hội đồng | Xem nhanh | Minh chứng |
|---|---|---|
| Phần lượng tử nằm ở đâu? | [Kiến trúc](#kien-truc) · [Mạch](#mach) | [Bộ giải NumPy](../backend/app/services/qubo_solver.py) · [Mạch Qiskit](../QuantumRegTech-QPU/pilot.py) |
| Có cải thiện so với chọn đều? | [Thiết kế kiểm thử](#kiem-thu) · [Kết quả](#ket-qua) | [40 dòng dữ liệu](../QuantumRegTech-QPU/benchmark.csv) |
| Vì sao chỉ chọn một tập mã có thể làm mất nghiệm tốt? | [Nghiên cứu tình huống](#tinh-huong) | [Đủ 20 tổ hợp](../QuantumRegTech-QPU/audit.csv) |
| Có thể chạy trên 154 mã hay QPU thật? | [Phần cứng](#qpu) · [Mở rộng](#mo-rong) | [Chi phí biên dịch](../QuantumRegTech-QPU/fake_compile.json) |
| Làm sao kiểm tra độc lập? | [Tái lập](#tai-lap) · [Demo và phản biện](#demo) | [Chương trình kiểm thử](../QuantumRegTech-QPU/benchmark.py) |

## 1. Tóm tắt nghiên cứu

Một chuyên viên cần chọn đúng K doanh nghiệp để phân tích sâu và phân bổ vốn. Sắp xếp từng mã theo điểm riêng bỏ qua quan hệ giữa các doanh nghiệp. Hai cổ phiếu có điểm cao nhưng thường biến động cùng chiều có thể làm tăng rủi ro khi cùng xuất hiện trong danh mục.

Nhóm nghiên cứu ba câu hỏi có thể kiểm tra độc lập.

1. **Ràng buộc.** Có thể duy trì đúng ba mã trong quá trình tối ưu không? Trên mô phỏng lý tưởng, trạng thái Dicke kết hợp bộ trộn XY cho xác suất đúng K xấp xỉ 100% ở cả 40 cấu hình.
2. **Chất lượng lấy mẫu.** Mạch có tập trung xác suất vào nghiệm tốt không? Trong ba kỳ có ngày quyết định đã qua, 26/30 cấu hình vượt xác suất chọn đều 5% để trúng nghiệm tối ưu. Kịch bản 2026 có thêm 10/10 cấu hình vượt mốc này. Cả 40 cấu hình có năng lượng kỳ vọng thấp hơn lấy mẫu đều trên các tập hợp lệ.
3. **Chất lượng quyết định cuối cùng.** Tập tối ưu khi chia đều vốn có còn dẫn đầu khi đổi tỷ trọng? Ở kỳ 2025, thứ hạng hai tập dẫn đầu đảo chiều. Thử nghiệm giữ ba tập rồi tối ưu lại tìm được phương án tốt nhất theo phép đối chiếu toàn bộ 20 tập.

**Điểm cần cân nhắc khi dùng kết quả.** Simulated Annealing (SA) cũng tìm thấy nghiệm tối ưu của bước chia đều ở 20/20 cặp kỳ và seed. Chưa có phép so sánh thời gian đầu cuối với ngân sách ngang nhau. Giá trị đã kiểm chứng là cơ chế giữ ràng buộc, cách phân phối xác suất thay đổi và phương pháp phát hiện sai lệch khi tách hai bước tối ưu. Chưa có căn cứ tuyên bố ưu thế lượng tử.

<a id="kien-truc"></a>
## 2. Kiến trúc và phạm vi sản phẩm

```mermaid
flowchart TD
    A["Giá tuần và chỉ tiêu tài chính"] --> C["Điểm từng mã và ma trận hiệp phương sai"]
    B["ESG và tín hiệu OSINT đã duyệt"] --> C
    C --> D["Chọn K mã với QUBO"]
    D --> E["Vét cạn hoặc SA trên CPU"]
    D --> F["QAOA với trạng thái Dicke và bộ trộn XY"]
    E --> G["Chấm năng lượng và kiểm tra đủ K"]
    F --> G
    G --> H["Web Hybrid giữ một tập"]
    G --> I["Pilot giữ tối đa ba tập đã đo"]
    H --> J["SLSQP phân bổ vốn"]
    I --> J
    J --> L["Kiểm tra giới hạn và so sánh mục tiêu cuối"]
```

AI hỗ trợ khai thác thông tin. Người dùng kiểm tra nguồn trước khi chấp nhận tín hiệu rủi ro. Với từng mã, bộ tối ưu lấy mức cao hơn giữa mức OSINT trong dữ liệu và mức được duyệt trong phiên. Khi mức mới cao hơn, bộ tối ưu tính lại rủi ro từ điểm nền và bảng phạt. Thay đổi này đi vào hệ số tuyến tính của bài toán. Thí nghiệm giữ nguyên mức gốc để tránh thay đổi đầu vào giữa các bộ giải.

| Thành phần | Công việc | Cách thực thi hiện tại |
|---|---|---|
| [Bộ máy tài chính](../src/lib/financial-engine.ts) | Đọc dữ liệu theo kỳ, cung cấp chỉ tiêu và mã | JSON tạo từ dữ liệu dự án |
| [Bộ tối ưu danh mục](../backend/app/services/portfolio_optimizer.py) | Tính điểm, hiệp phương sai, chọn ứng viên và phân bổ | CPU, NumPy và SciPy |
| [Bộ giải QUBO](../backend/app/services/qubo_solver.py) | Vét cạn, SA, QAOA với mixer X hoặc XY | CPU, QAOA dùng vector trạng thái |
| [Giao diện](../src/components/portfolio/PortfolioOptimizer.tsx) | Cấu hình, gửi yêu cầu và trình bày kết quả | Gửi POST khi bấm **Cập nhật đề xuất** |
| [Thử nghiệm Qiskit](../QuantumRegTech-QPU/pilot.py) | Dựng mạch, lấy mẫu, xếp lại tối đa ba phương án | Mặc định chạy CPU, có đường gửi IBM khi được kích hoạt |

### 2.1. Đọc đúng tên chế độ

- **Markowitz + ESG** tối ưu tỷ trọng liên tục trên các mã đưa vào. Không áp điều kiện phải giữ đúng K mã.
- **QUBO tỷ trọng đều** chọn đúng K mã và chia mỗi mã 1/K vốn.
- **QUBO Hybrid trên web** chọn một tập theo mục tiêu chia đều, sau đó dùng SLSQP điều chỉnh tỷ trọng trên tập ấy. Từ “Hybrid” ở giao diện mô tả hai giai đoạn. Người dùng cần xem thêm tên bộ giải để biết có dùng QAOA hay không.
- **Pilot Qiskit** dùng góc tối ưu trước trên CPU, chuẩn bị mạch và đánh giá nhiều tập đã đo. Chức năng xếp lại ba phương án nằm trong chương trình riêng.

| Lựa chọn | Hành vi theo số ứng viên sau lọc |
|---|---|
| Auto | Đến 4 dùng vét cạn, từ 5 đến 12 dùng QAOA mô phỏng, trên 12 dùng SA |
| QAOA thủ công | Tối đa 14 ứng viên, lấy theo điểm riêng khi vượt giới hạn |
| Exact thủ công | Tối đa 16 ứng viên |
| SA | Có thể xét toàn bộ tập mã đủ dữ liệu, không đảm bảo cực tiểu toàn cục |

Ví dụ, chọn 153 ứng viên, K = 5, Auto và toàn bộ phạm vi thì bộ giải chạy SA. K quyết định số mã giữ lại. Số ứng viên quyết định kích thước bài toán và nhánh Auto. Khi đã lọc theo điểm riêng, chuẩn vét cạn cũng chỉ áp dụng trên tập ứng viên còn lại.

## 3. Dữ liệu và tính nhất quán theo thời điểm

Tổng cộng có 154 mã phân biệt trong sáu kỳ. Từng kỳ có thể thiếu chỉ tiêu. Thí nghiệm cố định VNM, SAB, PAN, QNS, MCM và DBC, rồi chỉ giữ các kỳ có đủ sáu mã. Đây là nhóm có chủ đích để kiểm tra kỹ thuật, chưa đại diện mọi ngành.

| Năm dữ liệu | Mã có bản ghi | Ngày quyết định | Mốc giá cuối dùng trong thử nghiệm | Trạng thái |
|---|---:|---|---|---|
| 2021 | 145 | 01/05/2022 | 29/04/2022 | Đưa vào |
| 2022 | 149 | — | — | Thiếu PAN |
| 2023 | 150 | — | — | Thiếu SAB |
| 2024 | 153 | 01/05/2025 | 29/04/2025 | Đưa vào |
| 2025 | 153 | 01/05/2026 | 29/04/2026 | Đưa vào |
| 2026 | 153 | 27/12/2026 | 18/12/2026 | Kịch bản có ngày quyết định sau ngày lập báo cáo |

[Nguồn giá tuần](../data/market_prices_weekly.csv) và [quy trình tạo chỉ tiêu](../scripts/build-financial-engine-data.mjs) là đầu vào để tái lập. Chương trình kiểm thử tắt đọc DB, kiểm tra sáu mã cùng ngày quyết định và giới hạn giá tới ngày trước thời điểm đó. Bản web có thể lấy giá mới hơn từ DB, nên cần đối chiếu nguồn khi tái hiện con số.

### 3.1. Ước lượng rủi ro

1. Trích cửa sổ khoảng 24 tháng, giữ thêm mốc đầu để tính lợi suất tuần đầu tiên. Lợi suất tuần bằng giá hiện tại chia giá tuần trước trừ một.
2. Kiểm tra tối thiểu 48 tuần cho từng mã và 48 tuần có dữ liệu chung. Ma trận hiệp phương sai chỉ dùng tuần đầy đủ cho tất cả mã trong tập.
3. Co rút ma trận mẫu theo Ledoit–Wolf về ma trận đường chéo có cùng phương sai trung bình. Nhân 52 để năm hóa.
4. Ước lượng phương sai VN-Index từ chuỗi tuần hợp lệ của chỉ số. Lấy phần bù rủi ro thị trường chia phương sai năm hóa để tính λ.

Ở kỳ 2025, cửa sổ giá từ 26/04/2024 đến 29/04/2026 có 102 quan sát chung, hệ số co rút 0,222355 và λ ≈ 2,787150. Sáu mã được sắp theo điểm giảm dần trước khi dựng mạch.

| Qubit | Mã | Điểm riêng | Phương sai năm hóa |
|---|---|---:|---:|
| q₀ | VNM | 0,269340 | 0,050945 |
| q₁ | SAB | 0,260985 | 0,062097 |
| q₂ | PAN | 0,231640 | 0,069017 |
| q₃ | QNS | 0,205380 | 0,028011 |
| q₄ | MCM | 0,197462 | 0,048408 |
| q₅ | DBC | 0,141580 | 0,079153 |

Xem [đầu vào đầy đủ](../QuantumRegTech-QPU/case.json) để kiểm tra cả các phần tử ngoài đường chéo. Giới hạn thời gian của chuỗi giá chưa đủ loại bỏ toàn bộ rủi ro nhìn trước. Trước khi đánh giá hiệu quả đầu tư cần kiểm tra ngày công bố từng báo cáo, điều chỉnh hồi tố và ảnh hưởng của việc chọn doanh nghiệp còn đủ dữ liệu.

## 4. Mô hình tối ưu từ điểm tài chính đến QUBO

### 4.1. Hàm mục tiêu liên tục

Với $N$ ứng viên, gọi $w$ là vector tỷ trọng, $a$ là vector điểm, $\Sigma$ là ma trận hiệp phương sai năm hóa. Ký hiệu $g$ là mức ưu tiên ESG để phân biệt với góc pha QAOA.

$$
a_i=\mu_i + g\,ESG_i-\delta R_{fin,i},\qquad
\lambda=\frac{MRP}{\operatorname{Var}(R_{VNIndex})}.
$$

$\mu_i$ là lợi suất kỳ vọng theo CAPM. Thí nghiệm đặt $g=0.30$ và $\delta=0.25$. Hai hệ số này phản ánh lựa chọn của người dùng trên thang điểm dự án. Nếu thay thang ESG hoặc rủi ro, cần hiệu chỉnh hệ số trước khi so sánh kết quả.

$$
\min_w F(w)=-a^Tw+\frac{\lambda}{2}w^T\Sigma w,\qquad
\sum_i w_i=1.
$$

Khi đã chọn tập $S$, đặt $w_i=0$ ngoài $S$ và $w_{min}\leq w_i\leq 0.40$ trong $S$. Pilot dùng sàn 2%. Điều kiện khả thi là $K w_{min}\leq1\leq0.40K$. Nếu sàn bằng 0, một mã được chọn vẫn có thể nhận tỷ trọng 0. Cần phân biệt số mã trong tập với số vị thế có vốn dương.

### 4.2. Chọn tập bằng biến nhị phân

Đặt $x_i=1$ khi chọn mã $i$, còn lại bằng 0. Thay $w=x/K$ và bổ sung hệ số phạt $A$ cho vi phạm số lượng, ta có mô hình **Quadratic Unconstrained Binary Optimization (QUBO)**.

$$
E(x)=-\frac{a^Tx}{K}+\frac{\lambda}{2K^2}x^T\Sigma x
+A\left(\sum_i x_i-K\right)^2.
$$

Ba số hạng lần lượt biểu diễn lợi ích có trọng số, rủi ro chung và chi phí vi phạm số lượng. Năng lượng càng nhỏ càng tốt. Trên tập hợp lệ, số hạng cuối bằng 0. Dùng $x_i^2=x_i$, công thức ma trận đối xứng trong `build_qubo` là

$$
Q=\frac{\lambda}{2K^2}\Sigma-\operatorname{diag}(a/K)
+A(\mathbf{1}\mathbf{1}^T-2KI),\qquad c=AK^2,\qquad E=x^TQx+c.
$$

Trong $x^T Qx$, mỗi cặp khác chỉ số xuất hiện hai lần. Hệ số của $x_ix_j$ với $i<j$ là $2Q_{ij}$. Bỏ qua hệ số hai sẽ làm sai cả chi phí tương tác lẫn góc quay của mạch.

### 4.3. Ánh xạ sang Hamiltonian

Ánh xạ $x_i=(I-Z_i)/2$, trong đó $Z_i$ là toán tử Pauli-Z. Ta thu được toán tử chi phí chéo trên cơ sở tính toán.

$$
H_C=C I+\sum_i h_i Z_i+\sum_{i<j}J_{ij}Z_iZ_j,
\qquad h_i=-\frac12\sum_j Q_{ij},\quad J_{ij}=Q_{ij}/2.
$$

Hằng số $C$ chỉ sinh pha toàn cục, có thể bỏ khi đo xác suất. Với độ lệch chuẩn năng lượng hợp lệ $s>0$, góc của RZ là $2\gamma h_i/s$ và góc của RZZ là $2\gamma J_{ij}/s$. Pilot dùng ma trận đã bỏ số hạng phạt vì trạng thái lý tưởng luôn thỏa K. Chi phí tài chính để chấm lại từng mẫu vẫn tính theo thang gốc.

<a id="mach"></a>
## 5. Thiết kế mạch QAOA có ràng buộc

### 5.1. Vì sao chọn Dicke và XY?

Sáu qubit biểu diễn 64 chuỗi bit. Chỉ 20 chuỗi có đúng ba bit 1. Chuẩn bị trạng thái Dicke giúp đặt toàn bộ xác suất ban đầu vào 20 chuỗi này.

$$
|D^N_K\rangle=\binom{N}{K}^{-1/2}\sum_{|x|=K}|x\rangle.
$$

Mỗi lớp QAOA thực hiện lần lượt hai phép biến đổi.

1. **Pha chi phí.** Mỗi trạng thái nhận pha phụ thuộc năng lượng. Xác suất chưa đổi ở bước pha.
2. **Trộn XY.** Áp dụng RXX và RYY lên từng cặp kề nhau trên vòng. Xử lý nhóm cạnh chẵn rồi nhóm cạnh lẻ. Tương tác ghép trạng thái 01 với 10 để tạo giao thoa, giữ nguyên số bit 1.

Với một cặp, $U_{ij}(\beta)=\exp[-i\beta(X_iX_j+Y_iY_j)/2]$. Ví dụ, trạng thái 01 chuyển thành $\cos(\beta)|01\rangle-i\sin(\beta)|10\rangle$. Mỗi cặp bảo toàn số bit 1, nên cả chuỗi thao tác cũng bảo toàn ràng buộc trong điều kiện lý tưởng. Các cạnh dùng chung qubit có thể không giao hoán. Thứ tự cạnh là một phần của cấu hình cần tái lập.

### 5.2. Tối ưu góc và lấy mẫu

Bộ giải NumPy tính phổ năng lượng, chuẩn hóa theo các trạng thái đúng K và dùng COBYLA giảm năng lượng kỳ vọng. Mỗi lớp có một góc pha $\gamma_l$ và một góc trộn $\beta_l$. Khi có nhiều lần khởi tạo, bộ giải chọn lần cho mục tiêu kỳ vọng thấp nhất.

Pilot 2025 dùng một lớp, $\gamma_1\approx0.73613$ và $\beta_1\approx-0.45340$ radian. Góc được tìm trước trên CPU. Qiskit dựng lại mạch và đối chiếu xác suất với mô phỏng NumPy. Ngay cả khi gửi mạch này lên thiết bị thật, phần tối ưu góc vẫn chạy trên CPU.

### 5.3. Từ bit đo đến mã cổ phiếu

```text
Vị trí hiển thị    q5    q4    q3    q2    q1    q0
Chuỗi 001011        0     0     1     0     1     1
Mã                 DBC   MCM   QNS   PAN   SAB   VNM
```

Đọc từ phải qua trái để tìm q₀, q₁ và q₃. Kết quả là VNM, SAB và QNS. Bảng ánh xạ này chỉ đúng cho thứ tự mã của kỳ 2025. Chương trình kiểm thử lưu thứ tự riêng cho từng kỳ trong cột `order`.

**Kiểm tra sai lệch khi giải mã.** Trong [bảng đếm mô phỏng](../QuantumRegTech-QPU/offline/counts.json), chuỗi 010101 xuất hiện 149 lần, nhiều hơn 142 lần của nghiệm tối ưu 001011. Do đó phải chấm năng lượng của từng mẫu hợp lệ. Chọn chuỗi phổ biến nhất sẽ cho quyết định khác.

<a id="kiem-thu"></a>
## 6. Thiết kế thực nghiệm và đối chứng

### 6.1. Ba phép kiểm tra độc lập

| Kiểm tra | Cấu hình cố định | Đại lượng cần kiểm tra |
|---|---|---|
| A. Dựng lại mạch | Kỳ 2025, 6 mã chọn 3, p = 1, seed 205, COBYLA 6 lần khởi tạo × tối đa 100 lượt đánh giá, 1.024 mẫu mỗi mạch | Trạng thái Dicke, năng lượng chuẩn, P(tối ưu) NumPy và Qiskit, phân phối đếm |
| B. Độ nhạy | Bốn kỳ, p = 1 hoặc 2, seed 11, 37, 79, 205 và 2026, ba lần khởi tạo × tối đa 180 lượt đánh giá, 2.000 mẫu mỗi cấu hình | Trung vị, khoảng dao động, xác suất đủ K, chênh lệch năng lượng |
| C. Phân bổ sau chọn tập | Kỳ 2025, 20 tổ hợp, sàn 2%, trần 40%, cùng điểm và ma trận | Xếp hạng trước và sau SLSQP, mức mất mát nếu chỉ giữ một tập |

Hai thí nghiệm A và B khác ngân sách tìm góc và seed. Chỉ so sánh số lớp trong thí nghiệm B. Số mẫu ảnh hưởng đến tần suất quan sát và nghiệm tốt nhất lấy được. Các xác suất lý tưởng trong báo cáo được tính trực tiếp từ bình phương biên độ của vector trạng thái.

### 6.2. Đối chứng và cách chấm

- **Vét cạn.** Tính $E^*$ là năng lượng thấp nhất trên 20 tập hợp lệ. Nhiều tập có thể cùng tối ưu. Ở bốn kỳ đã đo, mỗi kỳ có đúng một tập đạt cực tiểu theo sai số $10^{-12}$.
- **Lấy mẫu đều có ràng buộc.** Mốc chính là 1/20 = 5%. Nếu chọn đều trên 64 chuỗi, xác suất trúng tối ưu chỉ là 1/64 và xác suất hợp lệ là 20/64. Dùng mốc 1/64 làm đối chứng duy nhất sẽ phóng đại cải thiện do QAOA.
- **Đảo hệ số.** Giữ góc, đảo thứ tự gán chi phí cho qubit, sau đó vẫn đánh giá theo mục tiêu gốc. Đối chứng âm này kiểm tra độ nhạy với cách gán pha. Nó không đại diện cho một bộ giải cạnh tranh được tối ưu độc lập.
- **SA.** Mỗi lần chạy dùng 100 bước × ba lần khởi tạo. Mỗi cặp kỳ và seed dùng chung một kết quả SA cho hai mức p. Vì vậy chỉ có 20 lượt SA khác nhau. Ngân sách này khác cấu hình mặc định của ứng dụng.

Đặt $V$ là tập đúng K, $O$ là tập đạt năng lượng tối ưu và $p(x)$ là xác suất đo chuỗi $x$.

| Chỉ số | Định nghĩa và cách diễn giải |
|---|---|
| P(đủ K) | Tổng xác suất trên V. Dùng để phát hiện mất tính khả thi. |
| P(tối ưu) | Tổng xác suất trên O tính trên toàn bộ phép đo. Đây là chỉ số chính, kể cả khi đo thật có mẫu lỗi. |
| P(tối ưu khi đủ K) | P(tối ưu) chia P(đủ K). Chỉ báo cáo khi mẫu số dương. |
| Gap | Năng lượng trung bình trên V trừ đi $E^*$. Càng gần 0 càng tốt. |
| Tỷ lệ xấp xỉ trên web | Với QAOA và khoảng năng lượng khác 0, bằng 1 trừ Gap chia cho chênh lệch giữa mức tệ nhất và tốt nhất trên V. Đây là chỉ số chuẩn hóa trong dự án. |
| Đúng tối ưu | Kiểm tra mẫu tốt nhất sau nhiều lần đo. Không đồng nghĩa với P(tối ưu) bằng 100%. |

<a id="ket-qua"></a>
## 7. Kết quả và diễn giải

### 7.1. Đối chiếu mạch Qiskit với NumPy

| Cấu hình 2025 | Xác suất lý tưởng | Số mẫu tối ưu | Tần suất thực nghiệm CPU |
|---|---:|---:|---:|
| Chọn đều từ 20 tập | 5,00% | — | Mốc giải tích |
| Mạch XY đúng hệ số | 12,3587% | 142 / 1.024 | 13,8672% |
| Mạch đảo hệ số | 1,0851% | 14 / 1.024 | 1,3672% |

Mạch chính có xác suất lý tưởng cao gấp khoảng 2,47 lần mốc đều. [Chương trình pilot](../QuantumRegTech-QPU/pilot.py) kiểm tra chênh lệch xác suất tối ưu giữa Qiskit và NumPy nhỏ hơn $10^{-8}$, đồng thời so sánh năng lượng cực tiểu với giá trị lưu ở đầu vào. Kiểm tra này xác minh tính nhất quán trên ca thử, chưa xác minh hiệu năng phần cứng.

### 7.2. Đánh giá 40 cấu hình qua bốn kỳ

**Mỗi ô xác suất trình bày trung vị, tiếp theo là khoảng nhỏ nhất đến lớn nhất của năm seed.** Gap là trung vị của cùng nhóm. Các giá trị chưa làm tròn nằm trong [benchmark.csv](../QuantumRegTech-QPU/benchmark.csv).

| Kỳ | Một lớp | Hai lớp | Gap đều | Gap một lớp | Gap hai lớp |
|---|---:|---:|---:|---:|---:|
| 2021 | 18,90% (0,79–18,91%) | 59,45% (10,32–59,46%) | 0,040316 | 0,028288 | 0,008322 |
| 2024 | 6,38% (6,38–14,71%) | 17,67% (17,67–19,70%) | 0,057132 | 0,040475 | 0,021092 |
| 2025 | 12,36% (1,54–12,36%) | 16,40% (6,31–16,43%) | 0,033715 | 0,019949 | 0,015584 |
| 2026, kịch bản | 8,25% (7,23–12,38%) | 5,43% (5,43–15,55%) | 0,057848 | 0,039557 | 0,027714 |

**Ba quan sát quan trọng**

1. **Số lớp và chất lượng nghiệm.** Trong ba kỳ đã qua, hai lớp tăng trung vị xác suất trúng tối ưu. Ở kịch bản 2026, trung vị giảm khoảng 2,82 điểm phần trăm nhưng Gap vẫn giảm. Điều này phù hợp với việc COBYLA tối ưu năng lượng kỳ vọng trên cả phân phối. Thuật toán có thể chuyển xác suất từ nghiệm kém sang nhiều nghiệm gần tối ưu.
2. **Độ nhạy với seed.** Cùng một lớp năm 2021, xác suất thay đổi từ 0,79% đến 18,91%. Báo cáo riêng lần cao nhất sẽ che mất các lần dưới mốc 5%. Trong 40 cấu hình có bốn lần dưới mốc đều, đều thuộc nhóm một lớp.
3. **Đối chứng cổ điển.** SA đạt năng lượng chuẩn trong cả 20 lượt với sai số tuyệt đối dưới $10^{-10}$. So sánh tỷ lệ thành công cuối lượt của SA với xác suất một lần đo QAOA là không tương đương. Nên lập thêm đường cong chất lượng theo thời gian và số lượt đánh giá trước khi chọn bộ giải vận hành.

Năm seed của cùng một kỳ dùng chung dữ liệu. Các kỳ giá có thể chồng lấn. Tỷ lệ 36/40 là mô tả các cấu hình đã thử, không phải xác suất thành công ngoài mẫu. Thứ tự mã và các cạnh XY cũng thay đổi theo điểm từng năm, nên chưa thể quy toàn bộ chênh lệch giữa các kỳ cho một yếu tố.

### 7.3. Vì sao lấy nhiều mẫu có thể che mất sự khác biệt?

Nếu từng lần đo độc lập với cùng xác suất trúng $p$, xác suất thấy nghiệm tốt nhất ít nhất một lần sau $m$ phép đo là $1-(1-p)^m$. Bảng dưới là xác suất tính theo công thức với giả định lấy mẫu có hoàn lại, không phải số đo phần cứng.

| Số lần lấy mẫu | Chọn đều, p = 5% | QAOA lý tưởng ca A, p ≈ 12,36% |
|---:|---:|---:|
| 1 | 5,00% | 12,36% |
| 5 | 22,62% | 48,29% |
| 10 | 40,13% | 73,26% |
| 20 | 64,15% | 92,85% |
| 1.024 | Gần 100% | Gần 100% |

Với chỉ 20 tập, vét cạn không lặp cũng bảo đảm tìm được nghiệm trong 20 lần chấm. Vì vậy đội báo cáo xác suất một lần đo, Gap và tỷ lệ đúng K. Việc tìm được nghiệm sau 1.024 mẫu tự nó là bằng chứng yếu cho hiệu quả tính toán.

<a id="tinh-huong"></a>
## 8. Kiểm chứng quyết định cuối cùng bằng 20 tổ hợp

### 8.1. Tại sao QNS thay PAN khi chia đều?

| Tập mã | Điểm trung bình | Thành phần rủi ro | E chia đều |
|---|---:|---:|---:|
| VNM, SAB, PAN | 0,25398840 | 0,04151146 | −0,21247695 |
| VNM, SAB, QNS | 0,24523486 | 0,03267625 | **−0,21255861** |

Thay PAN bằng QNS làm giảm điểm trung bình khoảng 0,00875354, đồng thời giảm chi phí rủi ro khoảng 0,00883521. Phần giảm rủi ro lớn hơn phần mất điểm khoảng 0,00008167. Đây là mức thắng rất sát, có thể nhạy với sai số ước lượng hiệp phương sai.

### 8.2. Tại sao PAN trở lại khi cho phép phân bổ vốn?

| Tập từ danh sách ba ứng viên | F sau SLSQP | Tỷ trọng theo thứ tự mã |
|---|---:|---|
| VNM, SAB, QNS | −0,21445690 | 40,00% · 33,26% · 26,74% |
| VNM, SAB, PAN | **−0,21530940** | 40,00% · 37,61% · 22,39% |
| VNM, PAN, QNS | −0,21030668 | 40,00% · 22,74% · 37,26% |

SLSQP giảm tỷ trọng PAN từ 33,33% còn 22,39%. Tập chứa PAN có mục tiêu cuối thấp hơn khoảng 0,00085249. Đây là chênh lệch mục tiêu có điều chỉnh rủi ro và ESG, không được quy đổi trực tiếp thành phần trăm lợi nhuận.

### 8.3. Cách kiểm tra để tránh kết luận quá mức

1. Lọc các chuỗi đúng K **đã quan sát được** trong lấy mẫu. Loại trùng rồi xếp theo E.
2. Chọn tối đa ba tập tốt nhất và chạy SLSQP riêng với cùng sàn, trần và dữ liệu.
3. Đọc `xy.shortlist` và `xy.reranked` trong [report.json](../QuantumRegTech-QPU/offline/report.json). Trường `ideal` dùng phân phối lý tưởng, không thay thế số đếm.
4. Chạy [audit.py](../QuantumRegTech-QPU/audit.py) độc lập trên cả 20 tập. So sánh với giá trị nhỏ nhất tại cột `hybrid_energy` của [audit.csv](../QuantumRegTech-QPU/audit.csv).

Kết quả xếp lại trùng nghiệm tốt nhất khi xét cả 20 tập trong ca 2025. Mạch đảo hệ số cũng lấy được các tập dẫn đầu với ngân sách mẫu này. Kết quả cho thấy việc xếp hạng lại có ích, nhưng chưa chứng minh cần dùng QAOA để tạo danh sách ngắn. Trên tập lớn, ba ứng viên có thể bỏ sót tập tốt nhất sau phân bổ.

<a id="qpu"></a>
## 9. Biên dịch mạch và kế hoạch kiểm thử phần cứng

### 9.1. Chi phí trên mô hình thiết bị

[compile_check.py](../QuantumRegTech-QPU/compile_check.py) so sánh hai cách chuẩn bị trạng thái Dicke. Phiên bản gốc dùng phép quay có điều khiển tổng quát. Phiên bản cải tiến phân rã phép quay hai điều khiển thành chuỗi Ry và CX theo thứ tự mã Gray. Hai trạng thái đầu ra trước phép đo được đối chiếu tới pha toàn cục trên ca thử.

| Mạch chính, FakeSherbrooke | Seed biên dịch | Cổng hai qubit | Độ sâu |
|---|---:|---:|---:|
| Dựng cổng tổng quát | 205 | 186 | 827 |
| Phân rã theo mã Gray | 205 | 143 | 576 |
| Phân rã và chọn seed | 79 | 137 | 546 |

Ở cùng seed, thay phân rã tiết kiệm 43 cổng. Lựa chọn seed giảm thêm sáu cổng. Tổng mức giảm là 49/186 ≈ **26,34%**. Trình biên dịch thử các seed 205, 11, 37, 79, 101, 157, 251, 307. Tiêu chí chính là tổng số cổng hai qubit của mạch chính và đối chứng, tiếp theo là độ sâu lớn nhất của cặp. [Số liệu gốc](../QuantumRegTech-QPU/fake_compile.json) gồm cả hai mạch.

Chi phí này phụ thuộc sơ đồ kết nối và phiên bản phần mềm. Độ sâu 546 vẫn đáng kể. Chưa thể suy ra độ trung thực phép đo, tốc độ hay chi phí tiền tệ từ riêng số cổng. Khi đổi sang thiết bị khác cần biên dịch lại.

### 9.2. Tiêu chuẩn công nhận lần chạy QPU

IBM Quantum và Quantum Inspire là hai hướng thực thi dự kiến. Pilot IBM có trong mã nguồn. Hướng Quantum Inspire là thử nghiệm cục bộ riêng. Kết quả hiện tại trong `offline/report.json` ghi `StatevectorSampler CPU`.

| Trước khi chạy | Sau khi chạy |
|---|---|
| Khóa case, thứ tự qubit, góc, số mẫu, tiêu chí loại và ngân sách | Lưu tên thiết bị, ID job, trạng thái hoàn tất, ngày giờ và phiên bản SDK |
| Xác nhận thiết bị thật, quyền truy cập, hạn mức và chi phí | Lưu mạch đã định tuyến, số cổng, độ sâu và số mẫu thực nhận |
| Chuẩn bị mạch chính và đối chứng cùng điều kiện | Công bố bảng đếm gốc, tỷ lệ đúng K, trúng tối ưu thô và có điều kiện |
| Xác định trước số lần lặp, thứ tự thực hiện | Báo cáo cả lần thất bại, tách thời gian chờ, chạy và xử lý kết quả |

Khi không có mẫu hợp lệ, ghi nhận thất bại và không xuất tỷ trọng QPU. Nếu chỉ có một mạch hoàn tất, chưa kết luận về chênh lệch với đối chứng. Không đưa khóa API, CRN hoặc dữ liệu xác thực vào hồ sơ nộp thi.

<a id="mo-rong"></a>
## 10. Từ sáu qubit đến danh sách 154 mã

### 10.1. Giới hạn hiện tại

| Trường hợp | Quy mô | Hệ quả |
|---|---:|---|
| 6 chọn 3 | 20 tập | Có thể đối chiếu mọi tập |
| 154 chọn 3 | 596.904 tập | Cần xem xét vét cạn được tối ưu hóa trước khi dùng mô hình phức tạp |
| 154 chọn 10 | 1.534.076.755.992.935 tập | Vét cạn trực tiếp tốn kém |
| Mô phỏng 154 qubit đầy đủ | $16\times2^{154}\approx3,65\times10^{47}$ byte | Chỉ tính một vector complex128, chưa gồm các mảng trung gian |
| Chi phí dày đặc 154 qubit | Tối đa 11.781 cặp | Chưa tính định tuyến, chuẩn bị trạng thái và bộ trộn |

Bộ mô phỏng hiện tạo phổ trên toàn bộ $2^N$ trạng thái, ngay cả khi XY chỉ giữ xác suất trên tập đúng K. Giới hạn 14 ứng viên là lựa chọn triển khai. Có thể nghiên cứu mô phỏng trong cơ sở cố định K với kích thước $\binom{N}{K}$, nhưng kích thước này vẫn quá lớn trong trường hợp 154 chọn 10.

### 10.2. Đề xuất tìm kiếm cục bộ lai

Mục tiêu là cho phép các mã ngoài nhóm điểm cao nhất được xét lại nhờ tương quan thấp. Đây là thiết kế đề xuất, chưa tích hợp vào web.

1. Chạy SA tạo danh mục 10 mã. Cố định sáu mã thuộc tập $F$.
2. Đưa bốn mã còn lại cùng sáu mã ngoài danh mục vào nhóm $B$. Luân phiên ngành và mức tương quan để tránh luôn xét cùng một nhóm.
3. Dùng 10 qubit chọn đúng bốn trong mười mã nhóm $B$. Vẫn dùng mẫu số $K=10$ của danh mục đầy đủ khi tính năng lượng chia đều.
4. Ghép mỗi phương án với sáu mã cố định và phân bổ lại toàn bộ 10 mã bằng SLSQP. Chỉ chấp nhận khi mục tiêu cuối giảm và các giới hạn vẫn được đáp ứng.
5. Đổi nhóm và lặp đến khi hết ngân sách. Lưu số mã khác nhau đã được xét và số lần cải thiện nghiệm.

Gọi $y$ là biến nhị phân của nhóm $B$, $\mathbf{1}_F$ là vector đánh dấu các mã cố định. Bỏ phần hằng không ảnh hưởng đến xếp hạng, chi phí con khi chia đều là

$$
E_B(y)=-\frac{a_B^Ty}{K}
+\frac{\lambda}{2K^2}y^T\Sigma_{BB}y
+\frac{\lambda}{K^2}y^T\Sigma_{BF}\mathbf{1}_F,
\qquad \sum_i y_i=4.
$$

Số hạng cuối mang tương tác với sáu mã giữ lại. Nếu bỏ nó, bộ giải chỉ tối ưu quan hệ nội bộ nhóm đổi mã. Ở cấu hình này có 210 tập con, nên vét cạn là đối chứng mạnh và có thể hiệu quả hơn QAOA.

### 10.3. Điều kiện để quyết định có nên triển khai

- So sánh SA toàn tập, tìm kiếm cục bộ cổ điển, QAOA cục bộ và lấy mẫu đều. Dùng cùng nghiệm đầu, thứ tự nhóm, số lần gọi SLSQP và ngân sách thời gian.
- Đo tỷ lệ cải thiện F, chênh lệch với nghiệm chuẩn trên nhóm nhỏ, thời gian đầu cuối và độ ổn định qua nhiều lần chạy. Tính cả chi phí tìm góc, biên dịch, hàng đợi và xử lý sau đo.
- Khóa các tham số trước kỳ kiểm tra ngoài mẫu. Đánh giá lợi suất, biến động, sụt giảm tối đa, vòng quay danh mục và chi phí giao dịch so với chuẩn cùng kỳ. Không dùng giai đoạn đã chọn tham số để báo cáo như dữ liệu kiểm tra độc lập.
- Nếu chất lượng tương đương và phương án cổ điển ít tốn chi phí hơn, giữ phương án cổ điển cho vận hành. Tiếp tục dùng QAOA ở chế độ nghiên cứu.

<a id="tai-lap"></a>
## 11. Hướng dẫn tái lập và kiểm tra độc lập

### 11.1. Chạy lại ca 2025 đã đóng gói

Từ gốc repository, sao chép các tệp cần thiết sang thư mục tạm để bảo toàn kết quả gốc. Cần Python 3.12 và mạng để cài phụ thuộc lần đầu. Các lệnh thử nghiệm sau khi cài không gửi job cloud.

```bash
ROOT="$PWD"
WORK="$(mktemp -d)"
cp QuantumRegTech-QPU/{case.json,pilot.py,audit.py,compile_check.py,requirements.txt} "$WORK/"
cd "$WORK"
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python pilot.py
.venv/bin/python audit.py
.venv/bin/python compile_check.py
cd "$ROOT"
```

Môi trường tham chiếu dùng NumPy 2.5.5, SciPy 1.18.1, Qiskit 2.6.3 và qiskit-ibm-runtime 0.53.0. Đối chiếu `$WORK/offline/report.json` với [báo cáo máy đọc được](../QuantumRegTech-QPU/offline/report.json). Kiểm tra P lý tưởng ≈ 0,123587, tập đầu 001011 và tập xếp lại 000111. Số cổng biên dịch có thể thay đổi giữa các phiên bản.

### 11.2. Tạo lại dữ liệu kiểm thử bốn kỳ

Dùng môi trường backend đã cài theo [requirements.txt](../backend/requirements.txt) và phụ thuộc Node của dự án. Lệnh sau tạo lại dữ liệu tài chính và ghi đè `QuantumRegTech-QPU/benchmark.csv`. Sao lưu nếu đang lưu một thí nghiệm khác.

```bash
npm run data
backend/.venv/bin/python QuantumRegTech-QPU/benchmark.py
```

[benchmark.py](../QuantumRegTech-QPU/benchmark.py) sử dụng mã nguồn backend và dữ liệu CSV trong repository. Để tạo lại riêng `case.json` năm 2025 từ đầu, chạy `backend/.venv/bin/python QuantumRegTech-QPU/freeze.py` trong bản sao làm việc. Lệnh này thay đổi tệp đầu vào của pilot.

### 11.3. Tự kiểm tra các kết luận bằng Python chuẩn

```python
import csv
from pathlib import Path
from statistics import median

root = Path("QuantumRegTech-QPU")
with (root / "benchmark.csv").open() as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 40
assert len({(r["year"], r["layers"], r["seed"]) for r in rows}) == 40
assert all(abs(float(r["p_valid"]) - 1) < 1e-10 for r in rows)
assert all(float(r["gap"]) < float(r["random_gap"]) for r in rows)
assert sum(float(r["p_opt"]) > float(r["random"]) for r in rows) == 36
assert len({(r["year"], r["seed"]) for r in rows if r["sa_hit"] == "1"}) == 20
for year in sorted({r["year"] for r in rows}):
    for depth in ("1", "2"):
        group = [r for r in rows if r["year"] == year and r["layers"] == depth]
        print(year, depth, median(float(r["p_opt"]) for r in group))

with (root / "audit.csv").open() as f:
    sets = list(csv.DictReader(f))
assert len(sets) == 20
for key in ("equal_energy", "hybrid_energy"):
    best = min(sets, key=lambda row: float(row[key]))
    print(key, best["tickers"], best[key])
```

<a id="demo"></a>
## 12. Kịch bản trình bày và phản biện

### 12.1. Bảy phút trình diễn

| Mốc | Thao tác | Thông điệp |
|---|---|---|
| 0:00–0:45 | Chiếu hai nhóm PAN và QNS | “Nếu chỉ được giữ ba mã, vì sao cổ phiếu đứng thứ ba theo điểm riêng lại bị loại? Khi được đổi tỷ trọng, vì sao mã ấy trở lại?” |
| 0:45–1:30 | Mở hồ sơ một mã, chỉ kỳ dữ liệu và nguồn OSINT | “Người dùng xác nhận bằng chứng. Mô hình chuyển thông tin đã duyệt thành hệ số có thể truy ngược.” |
| 1:30–2:15 | Mở `/portfolio`, chọn toàn bộ, Auto, K = 10, bấm cập nhật | “Với tập lớn, hệ thống dùng SA. Đây là phương án cổ điển để vận hành.” |
| 2:15–3:30 | Bỏ chọn tất cả, chọn sáu mã thử nghiệm, K = 3, tỷ trọng đều, g = 0,30 và δ = 0,25. Chạy vét cạn rồi QAOA | “Ta có 20 đáp án hợp lệ để kiểm tra. Hãy xem năng lượng, xác suất đúng K và xác suất trúng tối ưu.” |
| 3:30–4:30 | Chọn Hybrid, sàn 2%, trần 40%, cập nhật | “Bước chọn tập là rời rạc. SLSQP chia vốn liên tục trên tập vừa chọn.” |
| 4:30–5:45 | Chuyển sang case.json và audit.csv kỳ 2025 | “Đổi tiêu chí phân bổ làm đảo thứ hạng. Pilot giữ ba tập và kiểm tra lại thay vì chốt ngay tập đầu tiên.” |
| 5:45–7:00 | Cho xem bảng bốn kỳ và số cổng | “Hai lớp không luôn nâng xác suất trúng. Chúng em đã xác định được giới hạn và cách kiểm tra tiếp trên thiết bị thật.” |

Khi thao tác, bấm **Cập nhật đề xuất** sau mỗi cấu hình. Mở **Thông số & ghi chú** để xem bộ giải thực tế. Giao diện mặc định dùng kỳ mới nhất, còn pilot cố định kỳ 2025. Nếu API lỗi, trình chiếu kết quả đã lưu và ghi rõ nguồn, kỳ, backend. Không dùng số liệu pilot để mô tả lần chạy web vừa thất bại.

### 12.2. Các câu hỏi khó

**QUBO có phải thuật toán lượng tử không?** QUBO là dạng biểu diễn hàm bậc hai trên biến nhị phân. Cùng một hàm được giải bằng vét cạn, SA hoặc QAOA. Phần lượng tử nằm ở trạng thái Dicke, pha chi phí, phép trộn XY và phép đo.

**Nếu đã biết đáp án thì mạch có được cài sẵn nghiệm không?** Trạng thái đầu phân bố đều trên các tập hợp lệ. COBYLA giảm năng lượng kỳ vọng. Nghiệm vét cạn dùng để kiểm chứng. Tuy nhiên bộ mô phỏng dùng toàn bộ phổ năng lượng, nên chưa thể dùng bài thử này để tuyên bố khả năng mở rộng.

**Tại sao có lúc P(tối ưu) thấp nhưng giao diện báo đúng tối ưu?** Một bên mô tả một lần đo. Bên còn lại mô tả mẫu tốt nhất của nhiều lần đo. Với 20 tập và hàng nghìn mẫu, lấy mẫu ngẫu nhiên cũng rất dễ trúng.

**Nếu SA đạt 20/20, vì sao tiếp tục nghiên cứu QAOA?** SA là đối chứng mạnh. Thí nghiệm kiểm tra cách giữ ràng buộc và thay đổi phân phối nghiệm. Muốn đưa QAOA vào vận hành phải chứng minh giá trị tăng thêm trong điều kiện đo ngang bằng.

**Nếu giám khảo yêu cầu mở job thật ngay tại sân khấu?** Trình bày đúng trạng thái CPU của hồ sơ hiện có. Chỉ gọi kết quả là phép đo phần cứng khi có ID job, tên thiết bị thật và bảng đếm tương ứng. Mạch đã biên dịch trên mô hình thiết bị chưa đáp ứng tiêu chí này.

**Tỷ lệ 12,36% có phải mức lợi nhuận kỳ vọng?** Đó là xác suất lý tưởng đo được tập tối ưu trong ca A. Lợi nhuận thực tế cần kỳ kiểm tra riêng, giá giao dịch, chi phí, quy tắc tái cân bằng và chuẩn đối chiếu.

**AI có thể tự làm thay đổi danh mục bằng một tin sai không?** Điểm rủi ro phụ thuộc mức đã ghi nhận trong dữ liệu và tín hiệu người dùng xác nhận. Rủi ro còn lại là nguồn gốc thông tin và lỗi đánh giá của người duyệt. Cần lưu nguồn, ngày công bố và quyết định chấp nhận.

## 13. Tài liệu tham khảo và hồ sơ kỹ thuật

1. Farhi, Goldstone và Gutmann (2014). [A Quantum Approximate Optimization Algorithm](https://arxiv.org/abs/1411.4028). Cơ sở thuật toán biến phân với pha chi phí và phép trộn.
2. Hadfield và cộng sự. [From the Quantum Approximate Optimization Algorithm to a Quantum Alternating Operator Ansatz](https://arxiv.org/abs/1709.03489). Thiết kế phép trộn theo miền khả thi.
3. IBM Quantum. [Run your first circuit on hardware](https://quantum.cloud.ibm.com/docs/en/ibm-quantum-compute/hello-world). Quy trình chuẩn bị và thực thi trên phần cứng.
4. QuTech. [Qiskit-QuantumInspire](https://qutech-delft.github.io/qiskit-quantuminspire/). Giao diện Qiskit cho hệ Quantum Inspire.
5. QuantumRegTech. [Công thức bộ máy tài chính](FINANCIAL_ENGINE.md), [đặc tả QUBO](QUBO.md), [kiểm thử bộ giải](../backend/tests/test_qubo_portfolio.py) và [kiểm thử hiệp phương sai](../backend/tests/test_portfolio_covariance.py).

**Kết luận.** Kết quả có ích nhất cho thiết kế sản phẩm là sự thay đổi thứ hạng khi được phân bổ lại vốn. Với bài toán nhỏ, đội có thể kiểm tra toàn bộ quyết định từ điểm tài chính đến chuỗi đo và tỷ trọng. Với tập lớn, bước tiếp theo là đánh giá xem danh sách ứng viên do QAOA tạo ra có cải thiện mục tiêu cuối dưới cùng ngân sách so với giải thuật cổ điển hay không.
