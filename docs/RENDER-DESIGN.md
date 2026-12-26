<!-- Author: Banh Vinh (@apacheservices68) -->
# Bảng Render (Export All): học từ Kdenlive

Đọc ngày 26/12/2026 từ mã nguồn Kdenlive nhánh `master`: `renderwidget.cpp`, `renderrequest.cpp`, `renderjob.cpp`, `renderpresetmodel.cpp`, `renderwidget_ui.ui`.
Kdenlive dùng giấy phép GPL: chỉ học cách làm, **không chép code**. Kế hoạch chung: [UI-V2.md](UI-V2.md), mục "Xuất gộp nhiều tab".

## Kdenlive làm thế nào

1. Bấm Render: ghi **toàn bộ project tại lúc đó** ra một file `.mlt` riêng. Sửa project sau đó không ảnh hưởng tới job đang chạy.
2. Một chương trình riêng (`kdenlive_render`) đọc file đó, dựng từng khung hình và mã hoá, báo tiến độ về qua socket.
3. Job vào **hàng đợi**, chạy từng job một. Trạng thái: chờ, đang bắt đầu, đang chạy, xong, lỗi, đã huỷ.
4. Định dạng là một chuỗi tham số có chỗ trống (`%quality`, `%audiobitrate`); thanh Quality chỉ điền số vào chỗ trống.
5. Kiểm tra trước khi chạy: project rỗng, file đích đã có (hỏi ghi đè), thư mục ghi được không, đủ dung lượng đĩa không (ước lượng), đang có job ghi cùng file.
6. Khi chạy: phần trăm, thời gian còn lại, số khung hình mỗi giây. Huỷ thì hỏi lại rồi xoá file dở.
7. Xong thì kiểm tra file có thật; lỗi thì hiện log. Có thể mở thư mục, phát file, hoặc tắt máy khi hết hàng đợi.

## Áp dụng vào app

| Phần của Kdenlive | App |
| --- | --- |
| File đích, hỏi ghi đè | Có. Ghi vào file tạm cùng thư mục, xong mới đổi tên, nên file cũ không hỏng khi lỗi hay huỷ |
| Danh sách định dạng | Danh sách ngắn: Gốc, TikTok / Reels, YouTube, Zalo / Telegram, tuỳ chỉnh (`export_options.PRESETS`); H.264, H.265. Tự dùng GPU khi có |
| Quality theo số CQ/QP | Theo bitrate video gốc (quy ước của app), 4 mức như Export settings |
| Cả project / vùng chọn | Cả video / các đoạn ở trang Cut |
| Rescale | Có |
| Xuất tiếng, phát sau khi xuất, mở thư mục, giữ metadata | Có, trong "Tuỳ chọn khác" |
| Ô xem tham số mã hoá | Có, chỉ đọc |
| Job Queue | Có: danh sách job, chạy từng job, huỷ, dọn job đã xong |
| Chụp lại project khi bấm Render | Có: job giữ bản sao cấu hình, sửa tiếp trong lúc xuất được |
| Tab Scripts, 2 pass, Scanning, Overlay timecode, Stem audio, tắt máy sau khi xuất | Bỏ, chưa cần |
| (không có) | **Danh sách các tab đã chỉnh, bỏ tick phần không muốn** |

Nút export ở mỗi tab giữ nguyên, bảng này là lựa chọn thêm.

## Cách dựng file

- Thứ tự user chốt: xoay → resize → crop → watermark / blur → phụ đề → audio → cắt → tốc độ → khác.
- **Luôn nén đúng một lần, không có file tạm** (user chốt 26/12/2026). Không làm giảm chất lượng blur so với nút export của tab: phải có phép đo so sánh trước khi bàn giao.
- Python chỉ gửi lớp phủ có độ trong suốt (vùng blur mặt, các lớp Keyframes), FFmpeg dán lên video gốc. Vùng không chỉnh sửa không đi qua RGB:
  đo trên video mẫu, đưa cả khung hình qua Python mất gần bằng một lần nén (40,4 dB so với 42,0 dB). Riêng xoá phông đổi gần hết khung hình nên gửi cả khung.
- Lớp phủ phải đổi sang đúng hệ màu của video (`get_color_args` trong `app/core/ffmpeg_config.py`), nếu không màu sẽ lệch.
- Chỉ cắt, không chỉnh gì khác thì giữ cắt lossless như nút của trang Cut, không nén lại.
- Không dùng tiến trình riêng như Kdenlive: FFmpeg đã là tiến trình riêng, chạy trong worker là đủ. Đóng app thì job dừng.
