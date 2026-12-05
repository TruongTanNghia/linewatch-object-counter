# Linewatch — đếm đối tượng qua vạch

Ứng dụng desktop Python/PySide6 dùng YOLO26 (Models/yolo26s.pt) để phát hiện
đối tượng và BoT-SORT bật Re-ID để duy trì ID giữa các khung hình. Bộ đếm theo
tâm bounding box. Một ID chỉ được ghi nhận khi tâm đi từ hẳn một phía của vạch
sang phía còn lại. Vùng đệm hai bên vạch lọc rung tọa độ, nên đối tượng đứng yên
trên vạch không bị cộng lặp.

## Khởi chạy trên Windows

Mở PowerShell tại thư mục dự án:

    python -m venv --system-site-packages .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python -m app.main

Môi trường .venv hiện tại được tạo với --system-site-packages để tái sử dụng
PyTorch/CUDA, Ultralytics, OpenCV và PySide6 đã có trên máy, tránh cài một bản
PyTorch CUDA dung lượng lớn lần nữa. Với máy mới, cài PyTorch phù hợp phần cứng
trước theo hướng dẫn chính thức của PyTorch; sau đó cài requirements.txt.
Nếu PowerShell chặn activate, có thể chạy trực tiếp:
    .venv\Scripts\python.exe -m app.main

Video demo mặc định là videos/Videos.mp4. Ứng dụng tự quay lại đầu video khi
phát hết; nút Chọn video mở video khác, Webcam dùng camera mặc định. Model được
nạp từ Models/yolo26s.pt. BoT-SORT Re-ID dùng cấu hình app/botsort_reid.yaml;
model: auto để Ultralytics chọn đặc trưng YOLO hoặc tải encoder Re-ID tương
thích nếu cần, nên lần chạy đầu tiên có thể cần Internet.

## Điều khiển

- Chọn video hoặc Webcam để đổi nguồn.
- Chọn vạch ngang/dọc và kéo thanh vị trí để di chuyển vạch.
- Bắt đầu, tạm dừng/tiếp tục hoặc xóa số đếm.
- Direction A/B là hướng tâm đi qua vạch; tổng hiển thị số lần cắt vạch.
- Các số ID, FPS xử lý và khung hình được cập nhật trực tiếp.
- Tốc độ từng track xuất hiện trên nhãn sau khi có đủ quỹ đạo; thẻ Average speed
  là trung bình các track đang đo, đơn vị px/s.

Inference chạy ở worker riêng để cửa sổ tiếp tục phản hồi. FPS là tốc độ xử lý
thực tế của model; kết quả phụ thuộc vào model, phần cứng, kích thước video và
điều kiện che khuất. Tốc độ px/s là tốc độ trên mặt phẳng ảnh. Muốn đo m/s hoặc
km/h cần hiệu chuẩn camera và cung cấp phép biến đổi mặt phẳng mặt đất sang đơn
vị thực.
