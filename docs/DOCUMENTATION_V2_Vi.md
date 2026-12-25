<!-- Author: Banh Vinh (@apacheservices68) -->
# Mini LosslessCut v2: hướng dẫn sử dụng

[English](DOCUMENTATION_V2.md) | Tiếng Việt | [Hướng dẫn giao diện cũ (v1)](DOCUMENTATION_Vi.md)

v2 là giao diện mới, nền tối. Khi mở app, chọn **Dùng thử v2**. Muốn quay lại bản cũ: **Trợ giúp > Chuyển sang giao diện cũ (v1)**. File và dự án dùng chung cho cả hai bản.

## Mục lục

1. [Làm quen](#1-làm-quen)
2. [Cắt](#2-cắt)
3. [Watermark & AI](#3-watermark--ai)
4. [Âm thanh](#4-âm-thanh)
5. [Crop](#5-crop)
6. [Đổi cỡ & Xoay, màu và fade](#6-đổi-cỡ--xoay-màu-và-fade)
7. [Phụ đề](#7-phụ-đề)
8. [Keyframe](#8-keyframe)
9. [Cài đặt xuất](#9-cài-đặt-xuất)
10. [Phím tắt](#10-phím-tắt)
11. [File kết quả](#11-file-kết-quả)
12. [Khi gặp lỗi](#12-khi-gặp-lỗi)

## 1. Làm quen

- **Mở video**: kéo file thả vào bất cứ đâu trên cửa sổ, hoặc bấm **Mở video**. 10 video gần nhất nằm ở **Tệp > Mở gần đây**.
- **Chuyển trang**: thanh ở đáy cửa sổ. Mọi trang dùng chung một video và một vị trí phát.
- **Nút xanh** ở góc dưới bên phải luôn là nút chạy của trang đang mở. Trang có nhiều công cụ thì nút theo công cụ bạn vừa mở hoặc vừa chỉnh (có vạch xanh ở tiêu đề).
- **Tiêu đề có mũi tên**: bấm để mở, bấm lại để đóng.
- **1.0x** là tốc độ phát, bấm để về 1x. **Vừa** đổi giữa xem vừa khung và cỡ thật 1:1. Cả hai chỉ đổi cách xem, không đổi file xuất.
- **Hoàn tác**: `Ctrl+Z`, làm lại: `Ctrl+Shift+Z`, dùng được ở mọi trang. File đã xuất thì không hoàn tác.
- **Nhật ký** ở đáy cột phải ghi lại mọi việc app làm; dòng mới nhất hiện ở thanh trạng thái.
- **Ngôn ngữ**: menu **Ngôn ngữ**, app sẽ hỏi khởi động lại.
- **Bản mới**: mỗi ngày app hỏi trang tải tối đa một lần và chỉ báo một dòng, không tự tải gì. Tắt ở **Trợ giúp > Báo khi có bản mới**.

Mỗi công cụ lưu một file mới cạnh video gốc, rồi app hỏi có xoá file gốc không. File gốc được chuyển vào thùng rác, không xoá hẳn.

## 2. Cắt

![Trang Cắt](images/v2/cut_vi.png)

Cắt không mã hoá lại nên rất nhanh và giữ nguyên chất lượng.

1. Phát video, bấm `I` ở điểm đầu và `O` ở điểm cuối.
2. Bấm **Thêm**. Lặp lại cho các đoạn khác. Kéo mép đoạn trên sóng âm để chỉnh.
3. Chọn **Tách thành nhiều file** hoặc kiểu ghép, rồi bấm **Xuất các đoạn (Lossless)**.

- Cắt thường bắt đầu ở keyframe gần nhất phía trước nên có thể dư một chút. Cần đúng từng khung hình thì tick **Bật Smart Cut**.
- **Số đoạn chia đều**: nhập 5 rồi bấm **Chia** để điền sẵn 5 đoạn của cả video vào bảng, sau đó chỉ việc xuất. Điểm cắt dời tới keyframe gần nhất nên độ dài chênh nhau một chút; cần đều tuyệt đối thì tick Smart Cut trước khi chia.
- **Track** chọn track giữ lại; **Giữ âm thanh** bật hoặc bỏ tiếng.
- **Chụp khung hình** lưu ảnh JPG hoặc PNG tại vị trí đang xem.
- **Công cụ nâng cao**: watermark nhanh, ghép nhiều video cùng định dạng, và **Cắt khoảng lặng** (tìm đoạn có tiếng nói rồi điền sẵn vào bảng).
- Video đứng và video ngang không nối thẳng với nhau được. Hãy chọn **Khung hình** ngay trong danh sách file, hoặc trong thông báo app hiện ra: **Khung của video rộng nhất, viền mờ** (chỉ có trong danh sách) hợp với các video cùng chiều nhưng khác độ rộng: video rộng nhất không có viền, video hẹp hơn được thêm viền mờ cho bằng chiều rộng đó. **Khung vuông, viền mờ** đặt mọi video vào khung vuông (tối đa 1920x1920) và lấp phần trống bằng chính hình đó làm mờ, **viền đen** đặt mọi video vào khung của video đầu tiên. Các cách này phải mã hoá lại và ghi ra `<tên>_Merged_<giờ>.mp4`.

## 3. Watermark & AI

![Trang Watermark & AI](images/v2/watermark_vi.png)

1. Gõ **Nội dung** rồi bấm **Thêm chữ**, hoặc bấm **Thêm ảnh**.
2. Kéo chữ hay ảnh trên video để đặt vị trí; chỉnh cỡ, xoay, màu, viền, độ đậm ở cột phải.
3. Mở **Bộ lọc AI** nếu muốn làm mờ mặt (hình dạng, kiểu và độ mờ) hoặc làm mờ nền.
4. Bấm **Xuất bằng AI**.

## 4. Âm thanh

![Trang Âm thanh](images/v2/audio_vi.png)

| Công cụ | Dùng để |
| --- | --- |
| Tắt tiếng / Âm thanh | Tắt toàn bộ, tắt các đoạn trong bảng, hoặc **Tắt tiếng thông minh** tự tìm tiếng nói. **Tiếng bíp** thay chỗ bị tắt |
| Âm lượng (dB) | Tăng âm lượng, có chặn méo tiếng |
| Độ lớn (LUFS) | Đưa tiếng về mức chuẩn của video mạng, podcast hoặc truyền hình |
| Sửa âm thanh (chống gif) | Thêm track im lặng để Telegram không biến video thành GIF, hoặc thay bằng file âm thanh khác |
| Lọc ồn | Bớt tiếng ồn đều như quạt, máy lạnh, tiếng xì |

**Lọc ồn**: chọn Nhẹ, Vừa hoặc Mạnh rồi bấm **Lọc ồn**. App tự đo mức ồn ở các đoạn lặng nên hợp nhất với giọng nói. Video có nhạc liên tục từ đầu tới cuối có thể bị đục tiếng, nên nghe lại trước khi xoá file gốc. Hãy bắt đầu với mức Vừa.

Các công cụ ở trang này giữ nguyên hình, chỉ xử lý tiếng.

## 5. Crop

![Trang Crop](images/v2/crop_vi.png)

1. Chọn tỉ lệ: **9:16** cho TikTok / Reels, **1:1**, **4:5**, **16:9**, hoặc **Tự do**.
2. Kéo trong khung để di chuyển, kéo các nút vàng để đổi cỡ, kéo ngoài khung để vẽ khung mới. Có thể gõ số chính xác.
3. Xem trước ở ô **Kết quả**, rồi bấm **Crop**.

- **Bám theo mặt**: đưa video tới chỗ thấy rõ mặt, đặt khung gần mặt đó rồi bấm. App dò cả video, sau đó khung tự đi theo mặt.
- **Tìm viền đen**: tự đặt khung vừa phần hình, bỏ viền đen.

## 6. Đổi cỡ & Xoay, màu và fade

![Trang Đổi cỡ & Xoay, đang mở Màu & fade](images/v2/resize_vi.png)

| Công cụ | Dùng để |
| --- | --- |
| Xoay & Lật | Xoay 90 / 180 / 270 độ hoặc lật; bấm **Xem thử** trước khi áp dụng |
| Đổi kích thước video | Đặt chiều rộng và cao |
| Tăng tốc & Làm chậm video | Đổi tốc độ hình, tiếng đi theo hoặc đặt riêng |
| Cắt nhiều đoạn | Giữ vài giây đầu của mỗi chu kỳ rồi ghép lại |
| Ổn định hình | Giảm rung |
| Màu & fade | Chỉnh màu, mờ dần đầu và cuối |

**Màu & fade**:

1. Dừng video ở cảnh muốn canh màu. Ảnh nhỏ hiện kết quả tại đúng chỗ đó.
2. Kéo **Độ sáng**, **Tương phản**, **Độ rực màu**, **Tông ấm** (sang phải là ấm, sang trái là lạnh).
3. Đặt **Fade đầu**, **Fade cuối** từ 0,5 đến 3 giây nếu muốn. Fade áp dụng cho cả hình lẫn tiếng và không hiện ở ảnh xem trước.
4. Bấm **Áp dụng màu**. **Đặt lại** đưa tất cả về 0.

## 7. Phụ đề

![Trang Phụ đề](images/v2/subtitle_vi.png)

1. Chọn nguồn: **Nhập văn bản**, **Mở file** (.srt, .vtt), hoặc **Phụ đề tự động** từ giọng nói. Khi đang mở video, có thể kéo thả file phụ đề vào cửa sổ.
2. Sửa giờ và nội dung ở **Sửa dòng**; **Lúc này** lấy vị trí đang phát.
3. Mở **Kiểu chữ** để đổi phông, cỡ, màu, viền, nền. Kéo chữ trên video để đặt vị trí.
4. Bấm **Ghi phụ đề vào video**.

Phụ đề tự động chỉ nhận tiếng Việt. Lần đầu app tải model giọng nói khoảng 740 MB, sau đó dùng không cần mạng. Nhớ đọc lại chữ trước khi xuất.

## 8. Keyframe

![Trang Keyframe](images/v2/keyframes_vi.png)

Cho chữ, ảnh hoặc vùng mosaic di chuyển theo thời gian.

1. Thêm layer chữ, ảnh hoặc mô-sắc (pixel) tại vị trí đang phát.
2. Tới thời điểm khác, kéo layer sang chỗ mới. App tự tạo keyframe và cho layer trượt giữa hai điểm.
3. Chọn cách chuyển động: đều, nhảy, hoặc mượt.
4. Bấm **Áp dụng**.

Với vùng mô-sắc, nút **Bám theo mặt** tự tạo keyframe để vùng che luôn nằm trên khuôn mặt, từ vị trí đang phát tới hết vùng.

## 9. Cài đặt xuất

![Hộp thoại Cài đặt xuất](images/v2/export-settings_vi.png)

Nút **Cài đặt: Như gốc** nằm cạnh nút xanh ở các trang Watermark & AI, Crop, Đổi cỡ & Xoay, Phụ đề và Keyframe. Một lựa chọn dùng cho cả năm trang, và trở về **Như gốc** khi mở lại app.

| Mẫu sẵn | Chất lượng | Độ phân giải |
| --- | --- | --- |
| Như gốc | Như gốc | Như gốc |
| TikTok / Reels | Cao | 1080p |
| YouTube | Cao | Như gốc |
| Zalo / Telegram | Nhẹ | 720p |

- **Chất lượng** tính theo bitrate video gốc: Cao khoảng 150%, Vừa 70%, Nhẹ 40%.
- **H.265** cho file nhỏ hơn nhưng máy cũ có thể không phát được. Chỉ dùng với file MP4, MOV, MKV, TS; loại khác vẫn là H.264.
- **Độ phân giải** tính theo cạnh ngắn, nên video dọc 1080p là 1080 x 1920. Video nhỏ hơn không bị phóng to. Công cụ Đổi kích thước dùng cỡ bạn nhập, bỏ qua mục này.
- Trang Cắt và Âm thanh không nén lại hình nên không có nút này.

## 10. Phím tắt

| Phím | Tác dụng |
| --- | --- |
| `Space` | Phát / tạm dừng, ở mọi trang |
| `]` / `[` | Phát nhanh hơn / chậm hơn 0.1 (từ 0.2x đến 10x) |
| `I` / `O` | Đặt điểm đầu / cuối đoạn (Cắt, Âm thanh) |
| `Ctrl+Z` / `Ctrl+Shift+Z` | Hoàn tác / làm lại |
| `Ctrl+W` | Đóng video, dừng các việc đang chạy |

Trên macOS dùng `Cmd` thay `Ctrl`. Khi đang gõ trong ô chữ, các phím này là chữ bình thường. Khác với v1: ở v1 `[` và `]` dùng để đặt điểm đầu / cuối.

## 11. File kết quả

| Công cụ | Tên file |
| --- | --- |
| Watermark & AI, watermark nhanh (Cut) | `<tên>_Watermark_<giờ>` |
| Tắt tiếng / Lọc ồn | `<tên>_SmartMute_<giờ>` / `<tên>_denoised` |
| Âm lượng | `<tên>_vol` |
| Crop / Đổi kích thước / Xoay | `<tên>_Crop_<giờ>` / `_Resize_<giờ>` / `_Rotate_<giờ>` |
| Ổn định hình / Màu & fade | `<tên>_stabilized` / `<tên>_color` |
| Phụ đề / Keyframe | `<tên>_sub` / `<tên>_kf` |

`<giờ>` là tháng_ngày_năm_giờ_phút_giây, ví dụ `phim_Crop_12_22_26_14_05_09.mp4`, nên lần xuất sau không ghi đè lần trước. Các công cụ khác trong bảng tự thêm số vào tên.

Các đoạn cắt ghép lại ở trang Cut ghi ra `<tên>_Merged_<giờ>` (`<tên>_SmartCut_<giờ>` khi bật Smart Cut).

Công việc đang làm được lưu vào `<tên video>.json` cạnh video và tự khôi phục khi mở lại. Cài đặt crop, xoay, màu và lọc ồn thì không được lưu.

## 12. Khi gặp lỗi

- Mở **Nhật ký** xem dòng cuối, bấm **Sao chép** để gửi kèm khi báo lỗi.
- **NVENC không có** ở thanh trạng thái: máy không có GPU NVIDIA phù hợp, app dùng CPU nên xuất chậm hơn.
- **Lọc ồn báo không có ồn**: các đoạn lặng vốn đã im, không cần lọc.
- App đơ hoặc tự tắt: gửi file `diagnostics.log`, xem [vị trí trong hướng dẫn v1](DOCUMENTATION_Vi.md#11-file-dự-án-và-cài-đặt-đã-lưu).
