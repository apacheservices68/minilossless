<!-- Author: Banh Vinh (@apacheservices68) -->
# Mini LosslessCut — Tài liệu cho người dùng

English: [DOCUMENTATION.md](DOCUMENTATION.md) · Giao diện mới: [DOCUMENTATION_V2_Vi.md](DOCUMENTATION_V2_Vi.md) · Tổng quan và tải về: [README_Vi.md](../README_Vi.md) · Các phiên bản: [CHANGELOG.md](CHANGELOG.md)

Đây là hướng dẫn của giao diện cũ (v1). Giao diện mới nền tối có hướng dẫn riêng: [DOCUMENTATION_V2_Vi.md](DOCUMENTATION_V2_Vi.md). **Xuất gộp (Render)**, lọc ồn, chỉnh màu, khung crop bám theo mặt và chia đều chỉ có ở v2.

Trên mỗi ảnh, **số trong vòng cam là số của bước** viết ngay bên dưới. Mọi nút chỉ hiện biểu tượng: **rê chuột vào để xem tên nút**. Tiến trình và lỗi hiện ở **Nhật ký chung** góc dưới bên phải cửa sổ.

## Mục lục

1. [Cơ bản](#1-cơ-bản)
2. [Cắt cơ bản / Chính](#2-cắt-cơ-bản--chính)
3. [Watermark nâng cao & AI](#3-watermark-nâng-cao--ai)
4. [Xử lý âm thanh](#4-xử-lý-âm-thanh)
5. [Crop video](#5-crop-video)
6. [Đổi cỡ & Xoay](#6-đổi-cỡ--xoay)
7. [Phụ đề](#7-phụ-đề)
    - [Phụ đề tự động (tạo phụ đề từ giọng nói)](#phụ-đề-tự-động-tạo-phụ-đề-từ-giọng-nói)
8. [Watermark keyframe thủ công](#8-watermark-keyframe-thủ-công)
9. [Sau khi xử lý xong](#9-sau-khi-xử-lý-xong)
10. [File đầu ra](#10-file-đầu-ra)
11. [File dự án và cài đặt đã lưu](#11-file-dự-án-và-cài-đặt-đã-lưu)
12. [Bàn phím và chuột](#12-bàn-phím-và-chuột)
13. [Cắt lossless hay mã hoá lại?](#13-cắt-lossless-hay-mã-hoá-lại)
14. [Xử lý sự cố](#14-xử-lý-sự-cố)

## 1. Cơ bản

- **Cài đặt**: tải gói cho hệ điều hành của bạn ở trang Releases, giải nén rồi chạy `minilossless.exe` (Windows) hoặc `./minilossless` (Linux); trên macOS mở file `.dmg` rồi kéo app vào Applications. FFmpeg và model AI đã đi kèm.
- **Mở video**: bấm 📂 ở *Video nguồn* phía trên của bất kỳ tab nào. Mọi tab dùng chung một video, nhưng mỗi tab chỉ nạp video vào player của nó khi bạn mở tab đó: lần đầu mở tab (hoặc khi tab còn giữ video cũ) sẽ hiện vòng xoay khoảng một giây, tab đã có video thì mở ngay. Nhờ vậy app tốn ít bộ nhớ hơn.
- **Video AV1** (hay gặp khi tải từ Facebook, YouTube): app tạo trước một bản sao để xem, có thanh tiến trình. Cắt và xuất vẫn làm trên file gốc.
- **Đóng video**: `Ctrl+W` (`Cmd+W` trên macOS). Việc này cũng huỷ các tác vụ đang chạy của video đó.
- **GPU**: card NVIDIA là tuỳ chọn. Khi có, các công cụ mã hoá lại dùng NVENC / CUDA, và tự chuyển sang CPU nếu GPU lỗi.
- **Ngôn ngữ**: tiếng Anh hoặc tiếng Việt, app hỏi ở lần mở đầu tiên. Dùng 🌐 (góc trên bên phải) để đổi; app sẽ đề nghị khởi động lại.
- **Giao diện**: mỗi lần mở, app hỏi có dùng thử v2 không; **Giữ giao diện cũ** để mở bản này.
- **Xóa cache** (góc trên bên phải) xoá câu trả lời "xoá file gốc?" đã nhớ và đặt lại ngôn ngữ đã lưu.

![Hộp thoại chọn ngôn ngữ ở lần mở đầu tiên](images/v1/language_vi.png)

## 2. Cắt cơ bản / Chính

Cắt các đoạn video **không mã hoá lại**, nên nhanh và giữ nguyên chất lượng.

![Các bước cắt video](images/v1/cut_vi.png)

1. Bấm 📂 để mở video.
2. Phát video. Bấm `[` tại điểm bắt đầu và `]` tại điểm kết thúc, hoặc dùng hai nút này. Có thể gõ thời gian vào ô **Đầu** và **Cuối**.
3. Bấm ➕ để thêm đoạn. Lặp lại cho các đoạn khác.
4. Các đoạn nằm trong bảng và trên timeline. Kéo mép đoạn để chỉnh; chọn một dòng để cập nhật (✏️) hoặc xoá (🗑️).
5. Chọn **Tách thành nhiều file**, hoặc **Cắt và ghép** thành một file.
6. Tick **Bật Smart Cut** khi cần đúng điểm cắt (xem [mục 13](#13-cắt-lossless-hay-mã-hoá-lại)).
7. Bấm ⚡ để xuất.

Timeline hiện các vạch keyframe; lăn chuột để phóng to / thu nhỏ, `Shift` + lăn chuột để cuộn.

### Các công cụ khác trong tab

![Track, chụp khung hình, watermark nhanh, ghép video, cắt khoảng lặng](images/v1/cut-tools_vi.png)

1. **Track**: 🎞️ bật / tắt track video, audio và sửa metadata (tiêu đề, ngôn ngữ). 🔊 giữ hoặc bỏ âm thanh.
2. **Chụp khung hình (📸)**: lưu khung hình hiện tại thành PNG hoặc JPG. Video hiện tại vẫn giữ nguyên.
3. **Watermark nhanh (💧)**: chèn chữ hoặc ảnh lên toàn bộ video (mã hoá lại).
4. **Ghép video (🔗)**: nối nhiều file, xem bên dưới.
5. **Cắt khoảng lặng (🔇)**: đặt độ dài khoảng lặng cần bỏ và phần chừa lại quanh tiếng nói. App tìm các đoạn có tiếng nói rồi điền vào bảng (có hỏi trước khi thay bảng cũ). Kiểm tra lại rồi xuất bằng ⚡.

### Ghép nhiều video

![Các bước ghép video](images/v1/merge_vi.png)

1. **Thêm file**.
2. Kéo thả để đổi thứ tự; file trên cùng phát trước.
3. Hoặc dùng **Lên**, **Xuống**, **Sắp xếp A→Z**.
4. Bấm **Ghép file**. App kiểm tra các file có hợp nhau không, rồi hỏi nơi lưu. Kết quả được nạp luôn, không hỏi xoá file gốc.

Các video phải cùng định dạng và cùng cỡ. Muốn nối video đứng với video ngang thì dùng v2.

## 3. Watermark nâng cao & AI

Mã hoá lại video kèm chữ, ảnh và làm mờ riêng tư.

![Các bước chèn chữ](images/v1/watermark_vi.png)

1. Gõ chữ.
2. Bấm ➕ để thêm, hoặc 🖼️ để thêm ảnh (PNG, JPG, WEBP hoặc BMP).
3. Kéo trên khung xem trước để đặt vị trí. Ảnh còn đổi cỡ, xoay và nghiêng được; bấm ❓ để xem cách làm.
4. Chỉnh cỡ, góc xoay, màu, viền và độ đậm của lớp đang chọn.
5. Bấm 🚀 để xuất. Kết quả là `<tên>_watermark_output.mp4`.

### Làm mờ khuôn mặt và hậu cảnh

![Các bước làm mờ khuôn mặt](images/v1/ai-blur_vi.png)

1. Tick **Khuôn mặt**. Số bên cạnh là % phần trên của khuôn mặt cần che, 0 là cả khuôn mặt.
2. Chọn hình dạng (vuông, elip hoặc thay bằng ảnh), kiểu (Gaussian, mô-sắc, hộp hoặc màu đặc) và độ mạnh.
3. Tick **Hậu cảnh** để làm mờ nền. Có thể dùng cả hai cùng lúc.
4. Bấm 🚀. App tự tìm mọi khuôn mặt.

Tick **CUDA** để dùng GPU NVIDIA. Ở v2 có thêm vùng xem thử kiểu mờ trước khi xuất.

## 4. Xử lý âm thanh

Hình ảnh được sao chép, không mã hoá lại.

### Tắt tiếng một số đoạn

![Các bước tắt tiếng một đoạn](images/v1/audio_vi.png)

1. Bấm `[` và `]` ở điểm đầu và cuối của đoạn cần tắt tiếng.
2. Bấm ➕.
3. Kiểm tra bảng và timeline.
4. Hoặc tick **Tắt toàn bộ** cho cả video, **Tắt tiếng thông minh** để app tự tìm tiếng nói.
5. Bấm 🚀 (`_smart_mute`).

### Tắt tiếng thông minh

![Các tuỳ chọn của tắt tiếng thông minh](images/v1/smart-mute_vi.png)

1. Tick **Tắt tiếng thông minh**.
2. 🎚️ **Ngưỡng**: thấp thì bắt nhiều tiếng hơn, cao thì chỉ bắt tiếng nói rõ.
3. ⏱️ **Thời lượng tối thiểu**: bỏ qua tiếng ngắn hơn số này.
4. ↔️ **Khoảng đệm**: tắt rộng thêm trước và sau tiếng nói.
5. **Chỉ lời nói** bỏ qua tiếng cười, la hét. **Gồm cả thì thầm** bắt thêm tiếng nói rất nhỏ, mép đoạn kém chính xác hơn.
6. **Tiếng bíp** thay chỗ bị tắt; có thể chọn file bíp riêng, nhỏ hơn 1 MB.
7. Bấm 🚀.

### Âm lượng, độ lớn chuẩn, sửa âm thanh

![Âm lượng, độ lớn chuẩn và sửa âm thanh](images/v1/audio-tools_vi.png)

1. **Âm lượng (dB)**: kéo thanh trượt hoặc gõ từ 0,001 đến 30 dB. Chỉ tăng, và bộ giới hạn chặn méo tiếng, nên video đã to có thể tăng ít hơn số bạn gõ. Bấm 🔊 (`_vol`).
2. **Độ lớn chuẩn**: đưa tiếng về mức của video trực tuyến (-14 LUFS), podcast (-16) hoặc phát sóng (-23). Bấm 📏 (`_loud`).
3. **Sửa âm thanh**: *Chống GIF* thêm một track im lặng; *Thay bằng âm thanh* dùng file bạn chọn (lặp lại nếu ngắn hơn video). Bấm 🎞️. Telegram biến video không có tiếng thành GIF, đó là lý do có chức năng này.

## 5. Crop video

![Các bước crop](images/v1/crop_vi.png)

1. Kéo khung crop trên khung xem trước. Thước hiện kích thước video và tô sáng vùng crop.
2. Hoặc gõ chính xác X, Y, chiều rộng, chiều cao.
3. ↩️ đặt lại khung.
4. Bấm ✂️ để crop (`_cropped`).

## 6. Đổi cỡ & Xoay

![Năm công cụ của tab Đổi cỡ & Xoay](images/v1/resize_vi.png)

1. **Xoay & Lật**: chọn 90°, 180°, 270° hoặc lật. 👁️ xem trước, 🔄 áp dụng (`_rotated`).
2. **Đổi kích thước**: đặt rộng và cao (🔒 *Giữ tỷ lệ* để không méo hình), bấm 📐 (`_resized`).
3. **Tăng tốc & Làm chậm**: chọn hướng và tốc độ video. Tick *Đổi tốc độ cả âm thanh* để tiếng chạy theo hình, bỏ tick để đặt tốc độ riêng. Khung hình/giây của file bằng số gốc nhân tốc độ (từ 1 đến 60), hoặc tự đặt. Bấm ⏩.
4. **Cắt nhiều đoạn**: giữ phần đầu của mỗi chu kỳ rồi ghép lại. *Độ dài đoạn giữ lại* là phần được giữ, *Lặp lại mỗi* là độ dài chu kỳ. Ví dụ 2 và 10: giữ 2 giây trong mỗi 10 giây. Timeline tô tối phần bị bỏ. Độ dài giữ lại phải nhỏ hơn chu kỳ, nếu không nút bị khoá. Bấm ✂️ (`_cut2s_every10s`). Video mã hoá lại theo bitrate gốc, audio sang AAC.
5. **Ổn định hình**: giảm rung. Chọn độ mạnh; **Zoom** phóng nhẹ để che mép trống sau khi chỉnh. Bấm 🎥 (`_stabilized`).

## 7. Phụ đề

![Các bước làm phụ đề](images/v1/subtitle_vi.png)

1. Chọn nguồn. **Nhập văn bản** bắt đầu với bảng trống, **Mở file** đọc `.srt` hoặc `.vtt`, **Phụ đề tự động** viết các dòng từ lời nói ([xem bên dưới](#phụ-đề-tự-động-tạo-phụ-đề-từ-giọng-nói)).
2. ➕ thêm một dòng tại vị trí đang phát, nằm phía trên dòng đang chọn.
3. Bấm một dòng để xem trên video, bấm đúp vào ô để sửa, kéo dòng để đổi thứ tự.
4. **Sửa dòng**: đổi thời gian bắt đầu, kết thúc và nội dung (⏱️ lấy thời gian đang phát), rồi bấm ✔️.
5. Kéo chữ trên khung xem trước để đặt vị trí.
6. **Kiểu chữ** của dòng đang chọn: phông, cỡ (% chiều cao video), màu, viền và nền chữ (chọn màu rồi chỉnh độ đậm; 0 = tắt). *Áp kiểu này cho tất cả các dòng* áp cho mọi dòng (giữ nguyên vị trí). *Từng chữ* tô màu chữ đang được đọc, cần các dòng từ Phụ đề tự động.
7. Bấm 🎬 để ghi phụ đề vào video mới `<tên>_sub.mp4`. Bước này mã hoá lại video với bitrate gốc; âm thanh được copy nguyên.

### Phụ đề tự động (tạo phụ đề từ giọng nói)

App nghe video, viết lại lời nói và gắn thời gian cho từng chữ. Chỉ nhận **tiếng Việt**: giọng ngôn ngữ khác (như tiếng Anh) sẽ ra chữ sai, và app không dịch. Khi hai giọng chồng nhau, app thường theo giọng to hơn, nhớ kiểm tra lại.

![Tab Phụ đề ở chế độ Phụ đề tự động: các dòng đã nhận dạng, khung xem trước và khối kiểu chữ](images/auto-caption-vi.png)

#### Bước 1: tải model giọng nói (một lần, tự động)

Chọn **Phụ đề tự động** trong tab Phụ đề. Lần đầu, app tự tải model giọng nói và hiện tiến trình. Bạn không phải cài hay gõ lệnh gì.

![Hộp thoại tải model giọng nói kèm thanh tiến trình](images/model-download-vi.png)

- Tải khoảng 740 MB, chỉ một lần. Để cửa sổ mở cho đến khi nó tự đóng. Sau đó nhận dạng chạy không cần mạng.
- Nếu bạn đóng cửa sổ, app hỏi lại: không có model thì không dùng được phụ đề tự động. Muốn tải sau, chọn lại Phụ đề tự động hoặc bấm **Tải model giọng nói**; app tải tiếp từ chỗ đã dừng.
- Nếu mất mạng, bấm **Thử lại**.

#### Bước 2: tạo phụ đề

1. Mở video (📂) và vào tab **Phụ đề**.
2. Chọn **Phụ đề tự động** (cạnh *Nhập văn bản* và *Mở file*).
3. Không bắt buộc: gõ **từ gợi ý** vào ô, ví dụ tên người, địa danh, tên sản phẩm có trong video, cách nhau bằng dấu phẩy. App sẽ viết đúng chính tả hơn.
4. Bấm **Tạo phụ đề tự động**. Thanh tiến trình chạy trong lúc app nghe; bấm **Hủy** để dừng. Nếu bảng đã có dòng, app hỏi trước khi thay.

Có GPU NVIDIA chạy được thì dùng GPU. Dùng CPU thì mất khoảng bằng độ dài video (CPU 12 luồng).

#### Bước 3: kiểm tra và sửa chữ

- Bảng được điền các dòng ngắn (khoảng 32 ký tự, 4 giây) kèm thời gian bắt đầu và kết thúc.
- Bấm một dòng để xem trên video. Sửa chữ sai bằng cách bấm đúp vào ô, hoặc sửa ở *Sửa dòng* rồi bấm ✔️. Sửa chữ không làm mất hiệu ứng tô từng chữ.
- Thêm (➕), xóa (🗑️) dòng như phụ đề gõ tay. ➕ thêm dòng phía trên dòng đang chọn; kéo một dòng để đổi vị trí. Thời gian của một dòng chỉ đổi khi bạn tự sửa. Luôn kiểm tra lại: tiếng ồn hoặc nhạc có thể bị nghe thành chữ.

#### Bước 4: chỉnh kiểu chữ

- Chọn một dòng, rồi đặt phông, cỡ, màu, viền và **nền chữ** (chọn màu rồi chỉnh độ đậm). Kéo chữ trên khung xem trước để đổi vị trí.
- **Áp kiểu này cho tất cả các dòng** cho mọi dòng cùng một kiểu (giữ nguyên vị trí).
- Tick **Từng chữ** và chọn màu **Tô chữ** để chữ đang được đọc đổi màu, như karaoke. Áp dụng cho mọi dòng. Dòng gõ tay hoặc mở từ file không có thời gian từng chữ nên không được tô.
- Chữ đổi màu **không hiện ở khung xem trước**, chỉ có trong video xuất ra.

#### Bước 5: ghi phụ đề vào video

Bấm 🎬 cạnh số dòng. Kết quả là file mới `<tên>_sub.mp4` (video được mã hoá lại):

![Một khung hình kết quả: chữ đang đọc được tô vàng trên nền tối](images/auto-caption-result.png)

#### Khi gặp lỗi

- **Nút Tạo phụ đề tự động bị mờ**: chưa tải model. Bấm **Tải model giọng nói** (bước 1).
- **Báo không đủ dung lượng đĩa**: giải phóng khoảng 850 MB ở ổ hệ thống rồi thử lại.
- **Báo không tìm thấy lời nói**: kiểm tra video có tiếng người nói tiếng Việt.
- **GPU lỗi**: app tự chạy tiếp bằng CPU.
- **Lỗi khác**: gửi kèm nội dung log và file `diagnostics.log` (xem [mục 11](#11-file-dự-án-và-cài-đặt-đã-lưu)).

## 8. Watermark keyframe thủ công

Chữ, ảnh và vùng làm nhòe di chuyển, đổi cỡ, xoay, nghiêng hoặc mờ dần theo thời gian, như keyframe trong phần mềm dựng video.

![Bước đầu: thêm layer](images/v1/keyframes-1_vi.png)

1. Đưa playhead tới chỗ layer bắt đầu xuất hiện, bấm 🅣 (chữ), 🖼️ (ảnh) hoặc ▦ (vùng pixelate).
2. Layer nằm trong danh sách.
3. Sửa chữ và màu ở *Thuộc tính layer*.
4. Kéo layer trên khung xem trước tới chỗ bắt đầu.

![Bước sau: thêm keyframe thứ hai](images/v1/keyframes-2_vi.png)

1. Đưa playhead tới thời điểm khác.
2. Kéo layer sang chỗ mới hoặc đổi cỡ. App tạo keyframe tại đó và cho layer trượt giữa hai điểm.
3. ⏮️ / ⏭️ nhảy giữa các keyframe; nút ở giữa thêm hoặc bỏ keyframe.
4. Chọn cách chuyển động: Tuyến tính, Rời rạc hoặc Mượt.
5. Bấm 🎬 để xuất.

Chi tiết:

**Layer**

- 🅣 thêm layer chữ, 🖼️ layer ảnh, ▦ vùng pixelate, đều tại vị trí đang phát. Chúng hiện đến hết video, trừ khi bạn đặt *Hiện từ / đến*.
- Danh sách layer chọn layer đang sửa và thứ tự chồng lớp.
- ✂️ xoá layer từ vị trí playhead trở đi (trước đó vẫn hiện); 🗑️ xoá cả layer.

**Keyframe**

1. Đưa playhead tới một thời điểm, rồi kéo layer trên khung xem trước (hoặc gõ X, Y, Kích thước, Xoay, Độ mờ). Một keyframe được tạo tại đó. Bấm mà không đổi gì thì không tạo.
2. Giữa hai keyframe, layer trượt mượt. Di chuyển playhead để xem.
3. Thanh hiện một hình thoi cho mỗi keyframe (màu đỏ khi playhead đang đứng trên nó) của layer đang chọn. ⏮️ / ⏭️ nhảy tới keyframe trước / sau. Nút ◆ thêm keyframe; khi đang đứng trên keyframe nó đổi thành ◇ và xoá keyframe đó. Layer luôn còn lại.
4. Ô chọn cạnh các nút keyframe đặt kiểu nội suy của layer, áp dụng ngay: **Tuyến tính** (đều), **Rời rạc** (nhảy tại mỗi keyframe), **Mượt** (đường cong mượt).

**Hoàn tác**: `Ctrl+Z` bỏ thay đổi vừa làm trên các layer (thêm, xoá, di chuyển, keyframe, số đã gõ, bám theo mặt), tối đa 100 bước; `Ctrl+Shift+Z` làm lại. Mở video khác thì các bước này bị xoá.

**Vùng pixelate (▦)**

- Khung đỏ trên khung xem trước: kéo để di chuyển, kéo góc để đổi cỡ, kéo ngay ngoài góc để xoay (`Shift`: từng nấc 15°); kích thước hiện trong khung. X, Y, rộng, cao và góc xoay có keyframe như layer khác.
- Khi thêm, một cửa sổ nhỏ hỏi **Cỡ khối X / Y** (độ thô của mosaic) và kiểu nội suy. Không đổi được sau đó: xoá vùng rồi thêm lại.
- Cỡ khối chỉ hiện khi đang chọn vùng pixelate.
- **Bám theo mặt (🙂)**: đưa playhead tới chỗ mặt xuất hiện, kéo vùng lại gần mặt đó rồi bấm 🙂 trong *Thuộc tính layer* (bấm lần nữa để dừng). Từ playhead đến hết vùng, app tự tạo keyframe vị trí, kích thước và góc xoay để vùng nằm trên khuôn mặt đó, kiểu nội suy chuyển thành Tuyến tính. Keyframe cũ sau playhead bị thay thế (app hỏi trước). Hãy phát video để kiểm tra; log báo khi không thấy mặt quá một giây.

**Xuất**: bấm 🎬 (nút cuối của hàng keyframe). Các layer được vẽ từng khung hình vào `<tên>_kf.mp4`. Bước này mã hoá lại video, và chậm hơn khi có nhiều layer chuyển động.

## 9. Sau khi xử lý xong

- File mới được nạp ngay ở tab đang mở, và ở các tab khác khi bạn mở chúng (có vòng xoay). Các ô nhập của công cụ vừa chạy được đặt lại để bạn làm tiếp ở tab khác.
![Hộp thoại hỏi xoá file gốc](images/v1/finished_vi.png)

- Một cửa sổ hỏi có xoá file gốc không (có thể kèm dữ liệu dự án). File được chuyển vào **thùng rác hệ thống**, không bị xoá hẳn. Tick *Ghi nhớ lựa chọn* để không bị hỏi nữa; **Xóa cache** để hỏi lại.
- Video hiện tại **không** bị thay sau: xuất đoạn cắt thành từng file riêng, chụp khung hình, hoặc khi bạn đã mở video khác trong lúc chờ.
- Tác vụ đang chạy hiện ngay trên nút của nó và không thể chạy hai lần.
- Đóng app khi đang xử lý sẽ hỏi xác nhận, dừng FFmpeg và xoá các file ghi dở.

## 10. File đầu ra

Được ghi cạnh video gốc; đa số công cụ tự thêm số khi file đã có. Bản cắt ghép, Watermark, Tắt tiếng, Crop, Đổi kích thước và Xoay dùng tên cố định nên ghi đè file của lần chạy trước: muốn giữ bản cũ thì đổi tên trước.

| Công cụ | Đầu ra |
| --- | --- |
| Cắt lossless, từng file | `<tên>_<n>_<start>_<end>.mp4` |
| Cắt lossless, ghép | `<tên>_merged.mp4` |
| Smart Cut | `<tên>_seg<n>_<start>_<end>.mp4` / `<tên>_smartcut_merged.mp4` |
| Watermark nâng cao & AI | `<tên>_watermark_output.mp4` |
| Tắt tiếng | `<tên>_smart_mute.mp4` |
| Âm lượng / Độ lớn chuẩn | `<tên>_vol.mp4` / `<tên>_loud.mp4` |
| Crop / Đổi kích thước / Xoay | `_cropped` / `_resized` / `_rotated` |
| Tăng tốc / Làm chậm | `_speed1_5x` / `_slow0_5x` (theo tốc độ đã chọn) |
| Cắt nhiều đoạn | `_cut2s_every10s` (theo số bạn nhập) |
| Ổn định hình | `<tên>_stabilized.mp4` |
| Phụ đề | `<tên>_sub.mp4` |
| Keyframe watermark | `<tên>_kf.mp4` |

## 11. File dự án và cài đặt đã lưu

- Công việc được tự động lưu vào `<tên_video>.json` cạnh video và khôi phục khi mở lại video. File giữ các đoạn, lớp phủ, dòng phụ đề cùng kiểu chữ, và các layer keyframe. Khung crop, xoay, đổi cỡ, tốc độ và tuỳ chọn âm thanh chỉ v2 mới lưu, trong cùng file này; v1 giữ nguyên phần đó.
- Câu trả lời đã nhớ (`delete_original.json`) và ngôn ngữ (`language.json`) nằm ở `%LOCALAPPDATA%\minilossless\` (Windows), `~/.cache/minilossless/` (Linux) hoặc `~/Library/Caches/minilossless/` (macOS).
- Nếu app đơ hoặc crash, nó ghi `diagnostics.log` vào thư mục đó (app đơ được ghi sau khoảng 8 giây). Hãy đính kèm file này khi báo lỗi.

## 12. Bàn phím và chuột

| Điều khiển | Tác dụng | Ở đâu |
| --- | --- | --- |
| `Space` | Phát / tạm dừng | Cắt cơ bản, Xử lý âm thanh |
| `[` / `]` | Đặt điểm đầu / cuối đoạn | Cắt cơ bản, Xử lý âm thanh |
| `←` / `→` | Tua 5 giây | Các player |
| `↑` / `↓` | Tăng / giảm âm lượng | Các player |
| `Ctrl+W` / `Cmd+W` | Đóng video, dừng tác vụ | Toàn app |
| Lăn chuột | Phóng to / thu nhỏ timeline | Timeline đoạn |
| `Shift` + lăn chuột | Cuộn timeline | Timeline đoạn |
| Kéo mép đoạn | Chỉnh điểm đầu / cuối | Timeline đoạn |

## 13. Cắt lossless hay mã hoá lại?

| | Cắt lossless | Smart Cut | Công cụ mã hoá lại |
| --- | --- | --- | --- |
| Tốc độ | Rất nhanh | Nhanh (chỉ mã hoá lại hai đầu) | Chậm hơn |
| Chất lượng | Giữ nguyên | Giữ nguyên trừ hai đầu | Mã hoá lại |
| Điểm cắt | Chỉ ở keyframe | Đúng từng khung hình | — |

Cắt lossless chỉ bắt đầu được ở keyframe (các vạch trên timeline). Nếu trong đoạn bạn chọn không có keyframe nào, đoạn cắt bắt đầu từ keyframe **ngay trước** điểm đầu, nên file có thể dài hơn đoạn đã chọn một chút. Cần đúng từng khung hình thì dùng Smart Cut.

Video quay màn hình thường có rất ít keyframe nên hiện tượng này rõ hơn.

## 14. Xử lý sự cố

- **Bấm nút mà không thấy gì**: có thể đang có tác vụ chạy (nút hiện tiến trình). Chờ, hoặc nhấn `Ctrl+W` để huỷ.
- **App không phản hồi sau khi xử lý xong**: chờ khoảng 10 giây, rồi xem `diagnostics.log` (mục 11) và báo lỗi kèm file đó. Hãy cập nhật bản mới nhất trước.
- **Video bị khựng khoảng 1 giây tại chỗ nối khi phát trong player của app** (player khác vẫn mượt): file được tạo bởi Smart Cut / merge của bản cũ. Hãy cắt hoặc ghép lại từ file gốc bằng bản hiện tại.
- **Phụ đề hoặc chữ sai font**: chọn font trong khối kiểu chữ; mặc định dùng font đi kèm app.
- **Tab còn hiện thời gian của video đã đóng** (phải nhấn `Ctrl+W` lần thứ hai): đã sửa ở bản 1.0.34, hãy cập nhật.
- **Kết quả trông sai**: đọc Nhật ký chung, ở đó có thông báo của FFmpeg.
- **Báo lỗi**: mở issue tại <https://github.com/apacheservices68/minilossless/issues> kèm phiên bản, các bước, log và `diagnostics.log`.
