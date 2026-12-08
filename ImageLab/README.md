# ImageLab – Nâng cao chất lượng ảnh bằng lọc trong miền tần số

## Chạy chương trình

1. Mở terminal tại thư mục `ImageLab`.
2. Tạo môi trường ảo (khuyến nghị): `python -m venv .venv`
3. Kích hoạt môi trường ảo trên Windows: `.venv\Scripts\activate`
4. Cài thư viện: `pip install -r requirements.txt`
5. Chạy: `python app.py`
6. Mở trình duyệt tại `http://127.0.0.1:5000`.

## Các phương pháp

- Ideal Low-pass, Gaussian Low-pass, Butterworth Low-pass trong miền tần số.
- Mean Filter với kernel 3×3 và 5×5 trong miền không gian.
- Thử nghiệm hàng loạt gồm D₀ = 20, 40, 60, 80 cho ba bộ lọc Fourier (Butterworth dùng n = 2), cùng Mean 3×3 và 5×5.

## Tiêu chí đánh giá

- PSNR: tính từ MSE trên ảnh RGB, đơn vị dB; thường cao hơn nghĩa là sai khác điểm ảnh so với ảnh tham chiếu thấp hơn.
- SSIM: tính trên ảnh xám bằng cửa sổ Gaussian cục bộ 11×11; gần 1 là tương đồng cấu trúc hơn.
- STD: độ lệch chuẩn cường độ ảnh xám; là chỉ số mô tả, không có chiều tốt/xấu cố định.
- Variance Laplacian: chỉ báo biến thiên biên/độ sắc nét; có thể tăng do nhiễu nên không được dùng độc lập để xếp hạng.

Ảnh sạch ban đầu được dùng làm ảnh tham chiếu. Khi bật nhiễu, cùng một ảnh nhiễu được đưa qua toàn bộ phương pháp trong một lượt batch. Bộ tạo nhiễu sử dụng seed 42 để kết quả có thể tái lập với cùng ảnh và thông số.

## Lưu ý khi bảo vệ

Không kết luận thuật toán tốt nhất chỉ dựa vào một chỉ số. Cần trình bày cùng lúc PSNR, SSIM, STD, Laplacian và ảnh kết quả. Kết luận chỉ có hiệu lực đối với ảnh, loại nhiễu, mức nhiễu và tham số đã thử nghiệm.
