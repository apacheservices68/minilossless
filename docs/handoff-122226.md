<!-- Author: Banh Vinh (@apacheservices68) -->
# Handoff 22/12/2026: giao diện v2

Tóm tắt phiên làm việc. Chi tiết kỹ thuật và quy ước nằm ở [UI-V2.md](UI-V2.md) (đọc mục Handoff trong đó sau file này).

## Tình trạng

- **Đã phát hành v1.0.46** (22/12/2026): `feature/ui-v2` đã merge vào `master` (`ac03b11`), đã push và gắn tag. Release có đủ `minilossless-win64.zip` và `minilossless-linux64.tar.gz`.
- `feature/ui-v2` ngang `master` cộng các commit handoff sau đó (chưa push). Làm tiếp trên nhánh này.
- Test: 879 passed trên máy user; CI xanh cả Windows và Linux, gồm cả bước chạy thử bản đóng gói. Nhánh kiểm tra `windows-check-1046` đã xoá.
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
| Tên file có ngày giờ cho 5 công cụ và Crop bám mặt | `4cfcf55` |
| Tên file có ngày giờ cho watermark nhanh; CHANGELOG, phiên bản 1.0.46 | `37197e7` |
| Test không phụ thuộc font và dấu đường dẫn; CI in tên mọi test hỏng | `3f5a719` |

## Tên file xuất ra (v2)

User chọn đặt tên theo ngày giờ, không theo số: `<tên>_Crop_mm_dd_YY_HH_MM_SS.<đuôi>`. Nhãn: `Watermark` (trang Watermark & AI và watermark nhanh ở trang Cut), `SmartMute`, `Crop`, `Rotate`, `Resize`. Code: `app/ui_v2/output_names.py`; v1 giữ tên cũ.

## Lỗi đã biết, chưa sửa

**Bản cắt ghép ở trang Cut vẫn ghi đè file của lần xuất trước.** Có từ v1, phát hiện khi soát lại 22/12/2026. Mới ghi lưu ý trong hướng dẫn v1 và v2.

| Cách cắt | Tên file | Chỗ đặt tên |
| --- | --- | --- |
| Cắt thường, ghép | `<tên>_merged` | `app/ui/main_window.py:554` |
| Smart Cut, ghép | `<tên>_smartcut_merged` | `app/services/smartcut_service_v2.py:133` |

- Khi sửa: chỉ đổi ở v2. Tên này được đặt bên trong lúc chạy, không qua `worker.output_path`, nên `dated_output()` hiện có không dùng thẳng được. `app/services/export_worker.py` cũng có tên `_merged` nhưng app không dùng file này.
- User chưa chốt kiểu tên cho hai file này. Hợp lý nhất là theo kiểu ngày giờ ở trên; hỏi lại trước khi làm.
- Sửa xong thì bỏ lưu ý ở mục File đầu ra của `DOCUMENTATION_V2.md` và `DOCUMENTATION_V2_Vi.md`.

## Việc còn lại

1. Sửa lỗi ghi đè của bản cắt ghép (mục trên), gom chung với các tính năng kế tiếp.
2. **Chưa phát hành bản mới.** User muốn gom nhiều tính năng và sửa lỗi rồi mới build release một lần. Trong lúc đó chỉ commit trên nhánh.
3. Để dành, không tự làm: xuất gộp nhiều tab một lần. User thấy chưa cần; ghi chú và số đo ở `UI-V2.md`.

## Cuối phiên: autocli

Phần sau của phiên chỉ làm công cụ dòng lệnh autocli (chỉ có trên máy, không trong git): tự xoay, về HD, cắt viền đen, lọc ồn, `--cut`, chạy bằng GPU. Không đổi gì trong `app/`. Chi tiết: `autocli/docs/handoff-122226.md` trên máy user.

Có thể mang sang app, chưa làm, hỏi user trước:

- App cũng để YuNet chạy quá nhiều luồng OpenCV: giới hạn 3 luồng thì tốc độ như cũ mà CPU của phần tìm mặt giảm khoảng 2/3 (đo trên máy user). Blur mặt ở trang Watermark & AI có thể hưởng lợi.
- Blur mặt với video có fps không đều (điện thoại): autocli từng lệch tiếng vì đọc bằng OpenCV với một fps cố định. `app/services/ffmpeg_service.py` đọc theo cách tương tự; **chưa kiểm tra** xem app có bị không.

## Khi phát hành (chỉ khi user bảo)

1. Thêm mục vào `CHANGELOG.md` và sửa `APP_VERSION` trong `app/core/version.py` cùng lúc (có test so hai chỗ).
2. Đẩy nhánh `windows-check-<số bản>`: CI build, test và chạy thử bản đóng gói, không phát hành gì. Hỏng thì tên các test nằm ở annotation đầu tiên.
3. Cả Windows và Linux xanh thì merge `master`, push, gắn tag `v*`. Chờ đủ hai file trên trang Release rồi xoá nhánh kiểm tra.

## Chưa kiểm tra

- Máy Windows thật (CI chỉ là máy ảo): app từng crash ở đó khi chuyển nhiều tab. macOS: chưa thử, không có bản build.
- Màn hình thật của user. Kéo thả đã thử bằng thao tác chuột thật, nhưng trên màn hình ảo Linux (Xvfb), ở trang Cut và Watermark & AI.
- Lọc ồn trên giọng nói thật: mới đo bằng âm thanh giả lập.
- Crop bám theo mặt với video có nhiều người.

## Quyết định của user cần nhớ

- Mọi thay đổi giao diện làm riêng cho v2, không đụng v1. Lệnh FFmpeg cũ đang ổn thì giữ nguyên.
- Mỗi khối công cụ tự mở / đóng, không đóng khối khác. Nút xanh nằm cùng một chỗ ở mọi trang.
- `Space` chỉ là phát / tạm dừng. Không thêm phím tắt mới khi chưa hỏi.
- Việc user bảo "cho thông tin trước" thì trả lời rồi chờ đồng ý mới code.
- Gom nhiều tính năng và sửa lỗi rồi mới phát hành một lần.
- Phiên gần 400k token thì ghi handoff ra `docs/handoff-mmddYY.md` rồi báo user mở phiên mới.
- Commit chỉ đứng tên user. Không push, tag, build khi chưa được bảo. Không đưa video, tên hay đường dẫn video của user vào commit.

## Bài học kỹ thuật

- **Lọc ồn:** `afftdn` không tự biết mức ồn, phải đo rồi đặt `nf`; bộ lọc làm tiếng trễ 25 ms, đã bù.
- **Cài đặt xuất:** công cụ mới có nén lại hình phải gọi `export_options.adapt()`. Mặc định "Như gốc" trả lệnh về nguyên vẹn.
- **Kéo thả:** bắt sự kiện ở cửa sổ native (`window_drop.py`), vì ô chữ, bảng và khung hình tự nhận file thả vào chúng.
- **Resize & Rotate:** v1 không biết khối Màu & fade, nên nó khoá / mở theo khối Stabilize (`share_lock`).
- **Test:** chia file test thành nhóm nhỏ, chạy 3 tiến trình cùng lúc với `nice -n 19` và `OMP_NUM_THREADS=2`, khoảng 1 phút. Máy từng đơ vì quá tải, đừng tăng thêm.
- **Chụp ảnh có hình video:** `QT_QPA_PLATFORM=xcb` trên `Xvfb`, mỗi ngôn ngữ một màn hình riêng, rồi `primaryScreen().grabWindow(0)`.
- **Test giao diện:** đừng so bề rộng chữ hay số px sát máy này, vì font trên CI khác. So đường dẫn bằng `Path`, vì Qt trên Windows trả về `C:/...`.
