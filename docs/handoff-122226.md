<!-- Author: Banh Vinh (@apacheservices68) -->
# Handoff 22/12/2026: giao diện v2

Tóm tắt phiên làm việc. Chi tiết kỹ thuật và quy ước nằm ở [UI-V2.md](UI-V2.md) (đọc mục Handoff trong đó sau file này).

## Tình trạng

- Nhánh `feature/ui-v2`, hơn `master` 67 commit tính tới trước file này. **Chưa push, chưa merge, chưa tag.**
- Toàn bộ test: 871 passed (chạy sau phần code cuối, commit `9478e0b`). Phần smoke test cho công cụ media và UI v2 chạy OK từ mã nguồn.
- v1 không đổi giao diện và hành vi mặc định.
- File chưa commit là của user, để nguyên: `docs/images/short-video-sample.png`, `docs/short-video-stack.md`.

## Đã làm trong phiên này

| Việc | Commit |
| --- | --- |
| Phím `Space`, `[` `]` tốc độ, `I` `O` đánh dấu đoạn | `3f21d92`, `69a8397` |
| Sóng âm trên timeline Cut và Audio | `860d2e4` |
| Fit / 1:1 ở mọi trang | `6d632b4` |
| Crop: tỉ lệ sẵn, căn nhanh, khung kết quả, tìm viền đen | `39d7f9d` |
| Khối thu gọn trượt 0,25 giây; mỗi khối tự mở / đóng riêng | `a379678`, `cce456d` |
| Sắp lại Smart Mute | `6779d9f` |
| Crop bám theo mặt | `a393d70` |
| Hoàn tác / làm lại ở mọi trang | `f68f402` |
| Kéo thả video, 10 file gần đây, báo bản mới | `e3a057c` |
| Cài đặt xuất: chất lượng, H.264 / H.265, độ phân giải, mẫu sẵn | `e416361` |
| Lọc ồn (Audio), màu và fade (Resize & Rotate) | `9478e0b` |
| Hướng dẫn sử dụng v2 Anh / Việt, 16 ảnh | `1b5b47b` |

## Cần user quyết định

**5 công cụ ghi đè file kết quả của lần chạy trước.** Đây là lỗi có sẵn từ v1; các công cụ khác tự thêm số (`_2`, `_3`).

| Công cụ | Tên file | Chỗ đặt tên |
| --- | --- | --- |
| Watermark & AI | `_watermark_output` | `app/ui/advance_watermark_tab.py:278` |
| Tắt tiếng / Smart Mute | `_smart_mute` | `app/ui/components/audio/audio_processing_tab.py:172` |
| Crop thường (không bám mặt) | `_cropped` | `app/ui/components/crop/crop_video_tab.py:120` |
| Xoay | `_rotated` | `app/ui/components/utils/resize_rotate_tab.py:88` |
| Đổi kích thước | `_resized` | `app/ui/components/utils/resize_rotate_tab.py:123` |

- **Câu hỏi đã đặt, user chưa trả lời: có muốn sửa để 5 công cụ này tự thêm số vào tên file ở v2, như các công cụ khác, không?** Chưa sửa gì.
- Nếu làm: tên file nằm trong code tab v1, mà quy ước là không sửa UI v1, nên phải xử lý ở lớp v2. Watermark nhanh của trang Cut (`app/ui/main_window.py:636`) cũng đặt tên cố định, nên xem cùng lúc.
- Tài liệu v1 (`DOCUMENTATION.md`, `DOCUMENTATION_Vi.md`, mục File đầu ra) ghi "không bao giờ ghi đè" là sai. Hướng dẫn v2 đã ghi đúng thực tế; sửa code thì sửa lại mục 11 của cả hai bản hướng dẫn v2.

## Việc còn lại

1. Chờ câu trả lời ở mục trên.
2. CI Windows xanh trước khi bàn giao. Cần user cho phép push nhánh hoặc tag.
3. Khi phát hành: thêm mục vào `CHANGELOG.md` và sửa `APP_VERSION` trong `app/core/version.py` cùng lúc (có test so hai chỗ). CHANGELOG chưa có tính năng nào của v2.
4. Để dành, không tự làm: xuất gộp nhiều tab một lần. User thấy chưa cần; ghi chú và số đo ở `UI-V2.md`.

## Chưa kiểm tra

- Máy Windows, macOS và bản đóng gói có các tính năng mới.
- Màn hình thật của user. Kéo thả đã thử bằng thao tác chuột thật, nhưng trên màn hình ảo Linux (Xvfb), ở trang Cut và Watermark & AI.
- Lọc ồn trên giọng nói thật: mới đo bằng âm thanh giả lập.
- Crop bám theo mặt với video có nhiều người.

## Quyết định của user cần nhớ

- Mọi thay đổi giao diện làm riêng cho v2, không đụng v1. Lệnh FFmpeg cũ đang ổn thì giữ nguyên.
- Mỗi khối công cụ tự mở / đóng, không đóng khối khác. Nút xanh nằm cùng một chỗ ở mọi trang.
- `Space` chỉ là phát / tạm dừng. Không thêm phím tắt mới khi chưa hỏi.
- Việc user bảo "cho thông tin trước" thì trả lời rồi chờ đồng ý mới code.
- Commit chỉ đứng tên user. Không push, tag, build khi chưa được bảo. Không đưa video, tên hay đường dẫn video của user vào commit.

## Bài học kỹ thuật

- **Lọc ồn:** `afftdn` không tự biết mức ồn, phải đo rồi đặt `nf`; bộ lọc làm tiếng trễ 25 ms, đã bù.
- **Cài đặt xuất:** công cụ mới có nén lại hình phải gọi `export_options.adapt()`. Mặc định "Như gốc" trả lệnh về nguyên vẹn.
- **Kéo thả:** bắt sự kiện ở cửa sổ native (`window_drop.py`), vì ô chữ, bảng và khung hình tự nhận file thả vào chúng.
- **Resize & Rotate:** v1 không biết khối Màu & fade, nên nó khoá / mở theo khối Stabilize (`share_lock`).
- **Test:** chia file test thành nhóm nhỏ, chạy 3 tiến trình cùng lúc với `nice -n 19` và `OMP_NUM_THREADS=2`, khoảng 1 phút. Máy từng đơ vì quá tải, đừng tăng thêm.
- **Chụp ảnh có hình video:** `QT_QPA_PLATFORM=xcb` trên `Xvfb`, mỗi ngôn ngữ một màn hình riêng, rồi `primaryScreen().grabWindow(0)`.
