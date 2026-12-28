<!-- Author: Banh Vinh (@apacheservices68) -->
# Mini LosslessCut trên Mac: hướng dẫn sử dụng

[English](DOCUMENTATION_MACOS.md) | Tiếng Việt | [Bản cho Windows và Linux](DOCUMENTATION_V2_Vi.md) | [Trang chính](../README_Vi.md) | [Các phiên bản](CHANGELOG.md)

Mọi ảnh trong trang này chụp trên macOS 15. Trên mỗi ảnh, **số trong vòng cam là số của bước** viết ngay bên dưới.

## Mục lục

- [Cài đặt trên Mac](#cài-đặt-trên-mac)

1. [Làm quen](#1-làm-quen)
2. [Cắt](#2-cắt)
3. [Watermark & AI](#3-watermark--ai)
4. [Âm thanh](#4-âm-thanh)
5. [Crop](#5-crop)
6. [Đổi cỡ, xoay, tốc độ, màu](#6-đổi-cỡ-xoay-tốc-độ-màu)
7. [Phụ đề](#7-phụ-đề)
8. [Keyframe](#8-keyframe)
9. [Xuất gộp mọi chỉnh sửa vào một file (Render)](#9-xuất-gộp-mọi-chỉnh-sửa-vào-một-file-render)
10. [Cài đặt xuất của từng trang](#10-cài-đặt-xuất-của-từng-trang)
11. [Phím tắt](#11-phím-tắt)
12. [File kết quả và file dự án](#12-file-kết-quả-và-file-dự-án)
13. [Khi gặp lỗi](#13-khi-gặp-lỗi)

## Cài đặt trên Mac

**Máy dùng được**: Mac chip Apple (M1 trở lên), macOS 15 trở lên. Mac Intel không dùng được. Để biết máy mình: menu Apple > **Giới thiệu về máy Mac này**.

1. Tải `minilossless-macos-arm64.dmg` ở [trang Releases](https://github.com/apacheservices68/minilossless/releases/latest) rồi bấm đúp để mở.
2. Kéo **Mini LosslessCut** vào **Applications**.

![Cửa sổ của file dmg: app và thư mục Applications](images/mac/install-dmg.png)

### Mở lần đầu

App chưa có chứng chỉ trả phí của Apple nên macOS chặn ở lần mở đầu tiên. Chỉ phải làm một lần:

1. Mở app trong **Applications**. macOS kiểm tra app trước (**Verifying**), có thể mất hơn một phút.
2. Khi hiện hộp dưới đây, bấm **Done** (Xong). Đừng bấm **Move to Trash**, nút đó xoá app.

   ![macOS báo chưa mở app: chọn Done](images/mac/install-blocked.png)

3. Mở **System Settings > Privacy & Security** (Cài đặt hệ thống > Quyền riêng tư & Bảo mật), kéo xuống mục **Security**, bấm **Open Anyway** (Vẫn mở) cạnh tên Mini LosslessCut, rồi xác nhận.

Không thấy **Open Anyway**? Mở app lại một lần cho hộp trên hiện ra, rồi quay lại trang này. Chỉ làm như vậy với file tải từ trang Releases ở trên.

FFmpeg và model AI đã có sẵn trong app. Chỉ riêng phụ đề tự động cần tải thêm model giọng nói ở lần đầu.

### Bản Mac khác gì bản Windows và Linux

- **Ổn định hình** chưa dùng được.
- Bản 1.0.51: tên hai tab ở đầu cửa sổ Render nằm trên nền xám nên khó đọc, vẫn bấm được. Bản 1.0.52 đã sửa, như trong ảnh.
- Xuất video bằng CPU, chưa dùng phần tăng tốc của chip Apple.
- Cửa sổ rộng ít nhất khoảng 1240 điểm. Nếu mép phải bị khuất: **Cài đặt hệ thống > Màn hình**, chọn mức có nhiều không gian hơn.

## 1. Làm quen

![Cửa sổ app sau khi mở video](images/mac/open_vi.png)

1. **Mở video**: bấm nút này, hoặc kéo file thả vào bất cứ đâu trên cửa sổ. 10 video gần nhất nằm ở **Tệp > Mở gần đây**.
2. **Chuyển trang** ở thanh dưới cùng. Mọi trang dùng chung một video và một vị trí phát.
3. **Khung xem**, sóng âm và các nút phát.
4. **Công cụ** của trang. Tiêu đề có mũi tên thì bấm để mở, bấm lại để đóng.
5. **Nhật ký** ghi lại mọi việc app làm; dòng mới nhất cũng hiện ở thanh trạng thái.

Cần biết thêm:

- **Nút xanh** ở góc dưới bên phải luôn là nút chạy của trang đang mở. Trang có nhiều công cụ thì nút theo công cụ bạn vừa mở hoặc vừa chỉnh (có vạch xanh ở tiêu đề).
- **1.0x** là tốc độ phát, bấm để về 1x. **Vừa** đổi giữa xem vừa khung và cỡ thật 1:1. Cả hai chỉ đổi cách xem, không đổi file xuất.
- **Hoàn tác** `Cmd+Z`, làm lại `Cmd+Shift+Z`, dùng được ở mọi trang. File đã xuất thì không hoàn tác.
- **Menu nằm ở mép trên màn hình**, không nằm trong cửa sổ, như mọi app trên Mac: Tệp, Chỉnh sửa, Xem, Dự án, Công cụ, Ngôn ngữ, Trợ giúp.

  ![Thanh menu ở mép trên màn hình](images/mac/menu_vi.png)

- **Ngôn ngữ**: menu **Ngôn ngữ**, app sẽ hỏi khởi động lại.
- **Bản mới**: mỗi ngày app hỏi trang tải tối đa một lần và chỉ báo một dòng, không tự tải gì. Tắt ở **Trợ giúp > Báo khi có bản mới**.

### Có hai cách xuất

| | Nút xanh ở từng trang | Dự án > Xuất gộp (Render) |
| --- | --- | --- |
| Xuất | Chỉ công cụ của trang đó | Chỉnh sửa của mọi trang, một lần |
| Hợp với | Làm đúng một việc | Làm nhiều việc trên một video |
| Chất lượng | Mỗi lần xuất là một lần nén | Chỉ nén một lần nên hình nét hơn |

Mỗi nút xanh lưu một file mới cạnh video gốc, rồi app hỏi có xoá file gốc không. File bị xoá được chuyển vào thùng rác.

![Hộp thoại hỏi xoá file gốc sau khi xử lý xong](images/mac/finished_vi.png)

## 2. Cắt

Cắt không mã hoá lại nên rất nhanh và giữ nguyên chất lượng.

![Các bước cắt video](images/mac/cut_vi.png)

1. Bấm vào sóng âm để tới chỗ cần cắt. Lăn chuột để phóng to, `Shift` + lăn để cuộn.
2. Bấm **Đặt đầu (I)** ở điểm đầu, **Đặt cuối (O)** ở điểm cuối. Có thể gõ thời gian vào ô **Đầu** và **Cuối**.
3. Bấm **Thêm**. Lặp lại cho các đoạn khác.
4. Các đoạn nằm trong bảng và tô màu trên sóng âm. Kéo mép đoạn để chỉnh; chọn một dòng rồi **Cập nhật** hoặc **Xoá**.
5. Chọn **Tách thành nhiều file** hoặc **Cắt và ghép** thành một file.
6. Cắt thường bắt đầu ở keyframe ngay phía trước nên có thể dư một chút. Cần đúng từng khung hình thì tick **Bật Smart Cut**.
7. Bấm **Xuất các đoạn (Lossless)**.

### Các công cụ khác của trang Cắt

![Chia đều, track, chụp hình, watermark nhanh, ghép video, cắt khoảng lặng](images/mac/cut-tools_vi.png)

1. **Chia đều**: gõ số đoạn rồi bấm **Chia** để điền sẵn vào bảng. Điểm cắt dời tới keyframe gần nhất nên độ dài chênh nhau một chút; cần đều tuyệt đối thì tick Smart Cut trước khi chia.
2. **Track** mở bảng chọn track giữ lại; **Giữ âm thanh** bật hoặc bỏ tiếng.
3. **Chụp khung hình** lưu ảnh JPG hoặc PNG tại vị trí đang xem.
4. **Watermark** nhanh: chữ hoặc ảnh ở một góc, cho cả video.
5. **Ghép video...** nối nhiều file, xem bên dưới.
6. **Cắt khoảng lặng**: đặt độ dài khoảng lặng cần bỏ và phần chừa lại, bấm **Tìm đoạn có tiếng**. Bảng đoạn được điền bằng các đoạn có tiếng nói; kiểm tra rồi xuất.

![Bảng chọn track và sửa metadata](images/mac/tracks_vi.png)

Bỏ tick ở cột **Bật** để loại một track. Bảng dưới sửa thông tin của track đang chọn, ví dụ ngôn ngữ. Bấm **Lưu**.

### Ghép nhiều video

![Các bước ghép video](images/mac/merge_vi.png)

1. **Thêm file**.
2. Kéo thả để đổi thứ tự; file trên cùng phát trước.
3. Hoặc dùng **Lên**, **Xuống**, **Sắp xếp A→Z**.
4. Chọn **Khung hình** (bảng dưới).
5. Bấm **Ghép file**.

| Khung hình | Khi nào dùng |
| --- | --- |
| Nối thẳng (không mã hoá lại) | Các video cùng định dạng và cùng cỡ. Nhanh nhất |
| Khung của video rộng nhất, viền mờ | Cùng chiều nhưng khác độ rộng: video hẹp hơn được thêm viền mờ cho bằng video rộng nhất |
| Khung vuông, viền mờ | Trộn video đứng và ngang; khung tối đa 1920x1920 |
| Khung của video đầu tiên, viền đen | Trộn video đứng và ngang, lấp chỗ trống bằng màu đen |

Ba kiểu sau phải mã hoá lại nên lâu hơn. Nếu bạn nối thẳng video đứng với video ngang, app sẽ dừng lại và hỏi.

## 3. Watermark & AI

![Các bước chèn chữ](images/mac/watermark_vi.png)

1. Gõ **Nội dung**.
2. Bấm **Thêm chữ**, hoặc **Thêm ảnh** để dùng logo.
3. Kéo chữ hay ảnh trên video để đặt vị trí. Ảnh kéo góc để đổi cỡ, xoay hoặc nghiêng; bấm **Trợ giúp** để xem các thao tác.
4. Chỉnh cỡ, góc xoay, màu, viền, độ đậm của lớp đang chọn.
5. Bấm **Xuất bằng AI**.

### Làm mờ khuôn mặt và hậu cảnh

![Các bước làm mờ khuôn mặt, có vùng xem thử](images/mac/ai-blur_vi.png)

1. Mở **Bộ lọc AI**, tick **Khuôn mặt**. Số bên cạnh là phần trên của khuôn mặt cần che, 0 là cả khuôn mặt.
2. Chọn hình dạng (vuông, elip hoặc thay bằng ảnh), kiểu mờ và độ mạnh.
3. **Vùng xem thử** hiện ngay kiểu mờ đang chọn. Kéo nó lên khuôn mặt để xem. Đây chỉ là mẫu, không có trong file xuất: khi xuất, app tự tìm mọi khuôn mặt.
4. Tick **Hậu cảnh** nếu muốn làm mờ nền. Phần này không có xem thử.
5. Bấm **Xuất bằng AI**.

## 4. Âm thanh

Các công cụ ở trang này giữ nguyên hình, chỉ xử lý tiếng.

### Tắt tiếng một số đoạn

![Các bước tắt tiếng một đoạn](images/mac/audio_vi.png)

1. Đặt điểm đầu và cuối của đoạn cần tắt tiếng (`I`, `O`).
2. Bấm **Thêm**.
3. Kiểm tra bảng; đoạn cũng hiện trên sóng âm.
4. Hoặc tick **Tắt toàn bộ** để bỏ hết tiếng, **Tắt tiếng thông minh** để app tự tìm tiếng nói.
5. Bấm **Chạy xuất**.

### Tắt tiếng thông minh

![Các tuỳ chọn của tắt tiếng thông minh](images/mac/smart-mute_vi.png)

1. Tick **Tắt tiếng thông minh**.
2. **Ngưỡng**: thấp thì bắt nhiều tiếng hơn, cao thì chỉ bắt tiếng nói rõ.
3. **Thời lượng tối thiểu**: bỏ qua tiếng ngắn hơn số này.
4. **Khoảng đệm**: tắt rộng thêm trước và sau tiếng nói.
5. **Chỉ lời nói** bỏ qua tiếng cười, la hét. **Gồm cả thì thầm** bắt thêm tiếng nói rất nhỏ, mép đoạn kém chính xác hơn.
6. **Tiếng bíp** thay chỗ bị tắt; có thể chọn file bíp riêng, nhỏ hơn 1 MB.
7. Bấm **Chạy xuất**.

### Âm lượng, độ lớn chuẩn, lọc ồn

![Âm lượng, độ lớn, sửa âm thanh và lọc ồn](images/mac/audio-tools_vi.png)

1. **Âm lượng (dB)**: tăng tiếng từ 0,001 đến 30 dB, có chặn méo tiếng.
2. **Độ lớn (LUFS)**: đưa tiếng về mức chuẩn của video mạng (-14), podcast (-16) hoặc phát sóng (-23).
3. **Sửa âm thanh**: thêm track im lặng để Telegram không biến video thành GIF, hoặc thay tiếng bằng file khác.
4. **Lọc ồn**: bớt tiếng ồn đều như quạt, máy lạnh, tiếng xì. Hãy bắt đầu với mức **Vừa**.
5. Nút xanh chạy công cụ bạn vừa mở hoặc vừa chỉnh. Đọc tên trên nút trước khi bấm.

Lọc ồn đo mức ồn ở các đoạn lặng nên hợp nhất với giọng nói. Video có nhạc liên tục có thể bị đục tiếng, nên nghe lại trước khi xoá file gốc.

## 5. Crop

![Các bước crop](images/mac/crop_vi.png)

1. Chọn tỉ lệ: **9:16** cho TikTok / Reels, **1:1**, **4:5**, **16:9**, hoặc **Tự do**.
2. Kéo trong khung để di chuyển, kéo các nút vàng để đổi cỡ, kéo ngoài khung để vẽ khung mới.
3. Có thể gõ số chính xác. Các nút **Trái**, **Giữa**, **Phải**... đặt khung nhanh.
4. **Bám theo mặt**: đưa video tới chỗ thấy rõ mặt, đặt khung gần mặt đó rồi bấm; app dò cả video, sau đó khung tự đi theo mặt. **Tìm viền đen**: tự đặt khung vừa phần hình, bỏ viền đen.
5. Xem ô **Kết quả** rồi bấm **Crop**.

### Thấy ngay hình đã crop ở các trang khác

Đặt khung crop xong, không cần xuất: các trang Watermark & AI, Phụ đề và Keyframe hiện luôn hình đã crop, để bạn đặt chữ đúng chỗ.

![Trang Phụ đề hiện hình đã crop](images/mac/crop-elsewhere_vi.png)

Muốn xem lại hình gốc: mở menu **Xem** ở mép trên màn hình, bỏ tick **Hiện hình đã crop ở các trang khác**.

Nút xuất của từng trang vẫn chỉ làm việc của trang đó, không crop. Muốn có cả crop lẫn chữ trong một file thì dùng [Render](#9-xuất-gộp-mọi-chỉnh-sửa-vào-một-file-render).

## 6. Đổi cỡ, xoay, tốc độ, màu

![Sáu công cụ của trang Đổi cỡ & Xoay](images/mac/resize_vi.png)

1. **Xoay & Lật**: 90 / 180 / 270 độ hoặc lật; bấm **Xem thử** trước khi áp dụng.
2. **Đổi kích thước video**: nhập rộng và cao; **Giữ tỷ lệ** để hình không bị méo.
3. **Tăng tốc & Làm chậm video**, xem bên dưới.
4. **Cắt nhiều đoạn**: giữ vài giây đầu của mỗi chu kỳ rồi ghép lại. Ví dụ giữ 2 giây trong mỗi 10 giây. Thanh thời gian tô tối phần bị bỏ.
5. **Ổn định hình**: chưa dùng được trên Mac, nút bị khoá. Bản Windows và Linux có công cụ này.
6. **Màu & fade**, xem bên dưới.
7. Nút xanh chạy công cụ đang mở.

### Tăng tốc, làm chậm

![Các bước đổi tốc độ](images/mac/speed_vi.png)

1. Chọn **Tăng tốc** hoặc **Làm chậm**.
2. Kéo thanh **Tốc độ video**.
3. **Đổi tốc độ cả âm thanh**: bỏ tick thì có thanh riêng cho tiếng.
4. **Khung hình/giây**: để **Tự động**, hoặc chọn **Thủ công** rồi nhập.
5. Bấm **Áp dụng tốc độ**.

### Màu và fade

![Các bước chỉnh màu](images/mac/colour_vi.png)

1. Dừng video ở cảnh muốn canh màu, kéo **Độ sáng**, **Tương phản**, **Độ rực màu**, **Tông ấm** (sang phải là ấm, sang trái là lạnh).
2. **Fade đầu**, **Fade cuối**: từ 0,5 đến 3 giây, cho cả hình lẫn tiếng.
3. Ảnh nhỏ hiện kết quả tại đúng chỗ đang dừng. Fade không hiện ở đây.
4. Bấm **Áp dụng màu**. **Đặt lại** đưa tất cả về 0.

## 7. Phụ đề

![Các bước tạo dòng phụ đề](images/mac/subtitle_vi.png)

1. Chọn nguồn: **Nhập văn bản**, **Mở file** (.srt, .vtt), hoặc **Phụ đề tự động** từ giọng nói. Khi đang mở video, có thể kéo thả file phụ đề vào cửa sổ.
2. **Thêm** một dòng tại vị trí đang phát.
3. Bấm một dòng để xem trên video, bấm đúp vào ô để sửa, kéo dòng để đổi thứ tự.
4. **Sửa dòng**: đổi giờ và nội dung; **Lúc này** lấy vị trí đang phát.

![Kiểu chữ của phụ đề](images/mac/subtitle-style_vi.png)

1. Mở **Kiểu chữ** để đổi phông, cỡ, màu, viền, nền. **Áp kiểu này cho tất cả các dòng** áp cho cả bảng. **Từng chữ** tô màu chữ đang được đọc (cần dòng từ phụ đề tự động).
2. Kéo chữ trên video để đặt vị trí.
3. Bấm **Ghi phụ đề vào video**.

**Phụ đề tự động** chỉ nhận tiếng Việt. Lần đầu app tải model giọng nói khoảng 740 MB, sau đó dùng không cần mạng. Nhớ đọc lại chữ trước khi xuất. Các bước có hình nằm ở [hướng dẫn v1](DOCUMENTATION_Vi.md#phụ-đề-tự-động-tạo-phụ-đề-từ-giọng-nói), cách làm giống nhau.

## 8. Keyframe

Cho chữ, ảnh hoặc vùng mô-sắc di chuyển, đổi cỡ theo thời gian.

![Bước đầu: thêm layer](images/mac/keyframes-1_vi.png)

1. Đưa video tới chỗ layer bắt đầu xuất hiện, bấm **Nội dung** (chữ), **Thêm ảnh** hoặc **Mô-sắc (pixel)**.
2. Layer nằm trong danh sách; ▲ ▼ đổi thứ tự chồng.
3. Sửa chữ, màu, viền ở **Thuộc tính layer**.
4. Kéo layer tới chỗ bắt đầu.

![Bước sau: thêm keyframe thứ hai](images/mac/keyframes-2_vi.png)

1. Đưa video tới thời điểm khác.
2. Kéo layer sang chỗ mới hoặc đổi cỡ. App tự tạo keyframe và cho layer trượt giữa hai điểm.
3. **Khoá trước**, **Khoá sau** nhảy giữa các keyframe; nút giữa thêm hoặc bỏ keyframe tại chỗ đang đứng.
4. Cách chuyển động: **Tuyến tính** (đều), **Rời rạc** (nhảy), **Mượt**.
5. Bấm **Áp dụng**.

Với vùng mô-sắc, nút **Bám theo mặt** tự tạo keyframe để vùng che luôn nằm trên khuôn mặt, từ vị trí đang phát tới hết vùng.

## 9. Xuất gộp mọi chỉnh sửa vào một file (Render)

Chỉnh sửa ở bao nhiêu trang tuỳ ý, không cần xuất từng bước, rồi xuất một lần. Hình chỉ nén một lần nên nét hơn so với xuất nhiều lần nối tiếp.

Mở menu **Dự án** ở mép trên màn hình, chọn **Xuất gộp (Render)...**, hoặc bấm `Cmd+Enter`.

![Cửa sổ Render](images/mac/render_vi.png)

1. **File xuất**: tên và nơi lưu.
2. **Định dạng**: mẫu sẵn cho TikTok / Reels, YouTube, Zalo / Telegram, hoặc **Tuỳ chỉnh**.
3. **Chỉnh sửa đưa vào file, theo thứ tự này**: app tick sẵn những gì bạn đã chỉnh, bỏ tick để loại. Dòng mờ là chưa chỉnh. Tốc độ chỉ tự tick khi bạn đã chỉnh nó.
4. **Cả video** hoặc **Chỉ các đoạn ở trang Cắt**, các đoạn được ghép thành một file.
5. **Kết quả**: cỡ hình và độ dài của file. Lời nhắc, nếu có, hiện ngay bên dưới.
6. Bấm **Xuất ra file**.

Thứ tự luôn là: xoay, đổi cỡ, crop, làm mờ AI và watermark, keyframe, phụ đề, âm thanh, cắt, tốc độ, màu. Khung crop vẫn là đúng vùng bạn thấy ở trang Crop; nếu có đổi cỡ thì vùng đó lớn nhỏ theo. Nếu chỉ có cắt đoạn thì app không mã hoá lại.

Render **không gồm** các công cụ sau, hãy chạy chúng bằng nút của trang: Độ lớn (LUFS), Lọc ồn, Sửa âm thanh, Cắt nhiều đoạn và watermark nhanh.

![Các tuỳ chọn khác của Render](images/mac/render-more_vi.png)

1. **Chất lượng**, **Codec**, **Độ phân giải**, giống [cài đặt xuất](#10-cài-đặt-xuất-của-từng-trang).
2. Tick **Tuỳ chọn khác** để hiện các dòng này. **Xuất tiếng** bỏ tick thì file không có tiếng; **Giữ metadata** giữ thông tin của video gốc.
3. **Phát sau khi xuất**, **Mở thư mục sau khi xuất**.
4. Tham số FFmpeg, chỉ để xem.

![Hàng đợi Render](images/mac/render-queue_vi.png)

1. **Hàng đợi** hiện trạng thái, tiến độ và thời gian. Các việc chạy lần lượt; trong lúc chờ bạn vẫn chỉnh tiếp hoặc thêm việc mới.
2. **Huỷ job** dừng việc đang chọn và xoá file dở.
3. **Phát** hoặc **Mở thư mục** của file đã xong.
4. **Dọn danh sách** bỏ các việc đã xong khỏi bảng, file vẫn còn.

Render không thay video đang mở và không hỏi xoá file gốc.

## 10. Cài đặt xuất của từng trang

![Hộp thoại Cài đặt xuất](images/mac/export-settings_vi.png)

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

## 11. Phím tắt

| Phím | Tác dụng |
| --- | --- |
| `Space` | Phát / tạm dừng, ở mọi trang |
| `]` / `[` | Phát nhanh hơn / chậm hơn 0.1 (từ 0.2x đến 10x) |
| `I` / `O` | Đặt điểm đầu / cuối đoạn (Cắt, Âm thanh) |
| `Cmd+Z` / `Cmd+Shift+Z` | Hoàn tác / làm lại |
| `Cmd+Enter` | Mở Render |
| `Cmd+W` | Đóng video, dừng các việc đang chạy |
| `←` / `→` | Tua 5 giây, ở mọi trang |
| `↑` / `↓` | Tăng / giảm âm lượng, ở mọi trang |
| Lăn chuột / `Shift` + lăn trên sóng âm | Phóng to / cuộn (Cắt, Âm thanh) |

Khi đang gõ trong ô chữ, các phím này là chữ bình thường.

## 12. File kết quả và file dự án

File kết quả nằm cạnh video gốc.

| Công cụ | Tên file |
| --- | --- |
| Render | `<tên>_Render_<giờ>` |
| Cắt và ghép / với Smart Cut | `<tên>_Merged_<giờ>` / `<tên>_SmartCut_<giờ>` |
| Ghép video có khung | `<tên>_Merged_<giờ>` |
| Watermark & AI, watermark nhanh | `<tên>_Watermark_<giờ>` |
| Tắt tiếng / Lọc ồn | `<tên>_SmartMute_<giờ>` / `<tên>_denoised` |
| Âm lượng / Độ lớn | `<tên>_vol` / `<tên>_loud` |
| Crop / Đổi kích thước / Xoay | `<tên>_Crop_<giờ>` / `_Resize_<giờ>` / `_Rotate_<giờ>` |
| Tăng tốc / Làm chậm | `<tên>_speed1_5x` / `<tên>_slow0_5x` |
| Màu & fade | `<tên>_color` |
| Phụ đề / Keyframe | `<tên>_sub` / `<tên>_kf` |

`<giờ>` là tháng_ngày_năm_giờ_phút_giây, ví dụ `phim_Crop_12_22_26_14_05_09.mp4`, nên lần xuất sau không ghi đè lần trước. Các công cụ khác tự thêm số vào tên.

**File dự án** `<tên video>.json` nằm cạnh video, tự lưu và tự khôi phục khi mở lại video. Nó giữ đoạn cắt, chữ và ảnh, bộ lọc AI, phụ đề, keyframe, khung crop (cả khi bám theo mặt), xoay, đổi cỡ, tốc độ, màu và tuỳ chọn âm thanh. Muốn giữ dự án khi chuyển máy thì chép cả video lẫn file này.

## 13. Khi gặp lỗi

- Mở **Nhật ký** xem dòng cuối, bấm **Sao chép** để gửi kèm khi báo lỗi.
- **Render báo không có gì để xuất**: chưa có chỉnh sửa nào được tick, và định dạng vẫn như gốc.
- **Render nhắc có chữ nằm ngoài khung crop**: chữ đó sẽ không thấy trong file. Kéo nó vào trong khung.
- **NVENC không có** ở thanh trạng thái: bình thường trên Mac. App xuất video bằng CPU.
- **Lọc ồn báo không có ồn**: các đoạn lặng vốn đã im, không cần lọc.
- App đơ hoặc tự tắt: gửi file `diagnostics.log` trong thư mục `~/Library/Caches/minilossless/`. Trong Finder, bấm `Cmd+Shift+G` rồi dán đường dẫn này.
