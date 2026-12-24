# Thử nghiệm 6 qubit trên Quantum Inspire

Đăng ký tại https://www.quantum-inspire.com/ qua My QI. Dùng terminal trong thư mục có qi_pilot.py.
Máy hiện tại đã cài sẵn môi trường. Trên máy khác, tạo bằng hai lệnh sau.

    uv venv --python 3.12 ~/.local/share/quantumregtech-qi
    uv pip install --python ~/.local/share/quantumregtech-qi/bin/python -r requirements-qi.txt

## Đăng nhập và kiểm tra

    source ~/.local/share/quantumregtech-qi/bin/activate
    qi login
    python qi_pilot.py --list

Chọn tên đúng như danh sách in ra, loại QPU, đang hoạt động, ít nhất 6 qubit.
Đổi tên Tuna-9 trong ví dụ nếu cần. Dùng số shots trong hạn mức cho phép.

    python qi_pilot.py --submit "Tuna-9" --shots 1024 --out ~/Downloads/qi01

Kiểm tra quyền truy cập và quota trước khi gõ RUN. Hai job riêng gồm mạch chính và đối chứng đảo hệ số, mỗi job 1024 shots. Nếu đợi quá lâu, kiểm tra My QI rồi lấy lại kết quả với lệnh sau, không gửi lại.

    python qi_pilot.py --resume ~/Downloads/qi01

Lưu job.json, hai tệp QPY, counts.json và report.json. Nếu chỉ một job được gửi, xem trạng thái trên My QI trước khi quyết định chạy lại. Không dùng QPY không rõ nguồn gốc.

## Không cần đăng nhập

    python qi_pilot.py
    python pilot.py --out cpu-check

Lệnh đầu xuất cQASM tổng quát trong qi-export, chưa định tuyến theo phần cứng. Lệnh sau mô phỏng CPU. Chỉ báo cáo kết quả phần cứng khi có job QPU hoàn tất. Trong report.json, ideal là mô phỏng, xy và reverse_control là các kết quả đo của backend ghi ở run.backend. P(opt) tính trên toàn bộ shots, P(K) là tỷ lệ chọn đúng 3 mã. Không so sánh tốc độ với CPU chỉ dựa trên hai chỉ số này.

Tài liệu https://qutech-delft.github.io/qiskit-quantuminspire/
