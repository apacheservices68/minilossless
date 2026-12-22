<!-- Author: Banh Vinh (@apacheservices68) -->
# Mini LosslessCut — Tài liệu cho người dùng

English: [DOCUMENTATION.md](DOCUMENTATION.md) · Tổng quan và tải về: [README_Vi.md](../README_Vi.md) · Các phiên bản: [CHANGELOG.md](CHANGELOG.md)

Tài liệu này dành cho người dùng app. Mọi nút chỉ hiện biểu tượng: **rê chuột vào để xem tên nút**. Tiến trình và lỗi hiện ở **Global Log Console** góc dưới bên phải cửa sổ.

## Mục lục

1. [Cơ bản](#1-cơ-bản)
2. [Basic Cut / Main](#2-basic-cut--main)
3. [Advance Watermark & AI](#3-advance-watermark--ai)
4. [Audio Processing](#4-audio-processing)
5. [Crop Video](#5-crop-video)
6. [Resize & Rotate](#6-resize--rotate)
7. [Subtitle](#7-subtitle)
    - [Phụ đề tự động (tạo phụ đề từ giọng nói)](#phụ-đề-tự-động-tạo-phụ-đề-từ-giọng-nói)
8. [Manual Keyframes Watermark](#8-manual-keyframes-watermark)
9. [Sau khi xử lý xong](#9-sau-khi-xử-lý-xong)
10. [File đầu ra](#10-file-đầu-ra)
11. [File dự án và cài đặt đã lưu](#11-file-dự-án-và-cài-đặt-đã-lưu)
12. [Bàn phím và chuột](#12-bàn-phím-và-chuột)
13. [Cắt lossless hay mã hoá lại?](#13-cắt-lossless-hay-mã-hoá-lại)
14. [Xử lý sự cố](#14-xử-lý-sự-cố)

## 1. Cơ bản

- **Cài đặt**: tải gói cho hệ điều hành của bạn ở trang Releases, giải nén rồi chạy `minilossless.exe` (Windows) hoặc `./minilossless` (Linux). FFmpeg và model AI đã đi kèm.
- **Mở video**: bấm 📂 ở *Video Input Source* phía trên của bất kỳ tab nào. Mọi tab dùng chung một video, nhưng mỗi tab chỉ nạp video vào player của nó khi bạn mở tab đó: lần đầu mở tab (hoặc khi tab còn giữ video cũ) sẽ hiện vòng xoay khoảng một giây, tab đã có video thì mở ngay. Nhờ vậy app tốn ít bộ nhớ hơn.
- **Video AV1** (hay gặp khi tải từ Facebook, YouTube): app tạo trước một bản sao để xem, có thanh tiến trình. Cắt và xuất vẫn làm trên file gốc.
- **Đóng video**: `Ctrl+W` (`Cmd+W` trên macOS). Việc này cũng huỷ các tác vụ đang chạy của video đó.
- **GPU**: card NVIDIA là tuỳ chọn. Khi có, các công cụ mã hoá lại dùng NVENC / CUDA, và tự chuyển sang CPU nếu GPU lỗi.
- **Ngôn ngữ**: tiếng Anh hoặc tiếng Việt. Dùng 🌐 (góc trên bên phải) để đổi; app sẽ đề nghị khởi động lại.
- **Clear Cache** (góc trên bên phải) xoá câu trả lời "xoá file gốc?" đã nhớ và đặt lại ngôn ngữ đã lưu.

## 2. Basic Cut / Main

![Tab Basic Cut / Main](images/basic-cut.png)

Cắt các đoạn video **không mã hoá lại**, nên nhanh và giữ nguyên chất lượng.

1. Phát video. Bấm `[` tại điểm bắt đầu và `]` tại điểm kết thúc, hoặc gõ thời gian vào ô Start / End.
2. Bấm ➕ để thêm đoạn. Chọn một đoạn để cập nhật (✏️) hoặc xoá (🗑️). Kéo mép đoạn trên timeline để chỉnh.
3. Bấm ⚡ để xuất. Chọn **từng file riêng**, hoặc **ghép** các đoạn thành một file.
4. Bật **Smart Cut** khi cần đúng điểm cắt (xem [mục 13](#13-cắt-lossless-hay-mã-hoá-lại)).

Các công cụ khác trong tab:

- **Merge Videos (🔗)**: chọn nhiều file cùng định dạng và đặt thứ tự. App kiểm tra chúng tương thích trước khi ghép. Kết quả được nạp luôn, không hỏi xoá file gốc.
- **Tracks**: bật / tắt track video, audio và sửa metadata (tiêu đề, ngôn ngữ). **Keep audio** bật / tắt việc bỏ audio.
- **Snapshot (📸)**: lưu khung hình hiện tại thành PNG hoặc JPG. Video hiện tại vẫn giữ nguyên.
- **Watermark nhanh**: chèn chữ hoặc ảnh lên toàn bộ video (mã hoá lại).
- Timeline hiện các vạch keyframe; lăn chuột để phóng to / thu nhỏ, `Shift` + lăn chuột để cuộn.

## 3. Advance Watermark & AI

![Tab Advance Watermark & AI](images/advance-ai.png)

Mã hoá lại video kèm lớp phủ và làm mờ riêng tư.

- **Chữ (➕)**: gõ chữ, đặt cỡ, góc xoay, độ mờ, màu và viền. Kéo trên khung xem trước để đặt vị trí.
- **Ảnh (🖼️)**: chọn file ảnh. Bấm ❓ để xem cách di chuyển, đổi cỡ, xoay và nghiêng.
- **AI Filters**: *Face blur* (vuông, elip hoặc thay bằng ảnh; kiểu Gaussian, pixel, box hoặc che kín; độ mạnh; % phần trên của khuôn mặt cần che) và *Background blur*. Có thể dùng cùng lúc.
- Bấm 🚀 để render. Kết quả là `<tên>_watermark_output.mp4`.

## 4. Audio Processing

![Tab Audio Processing](images/audio.png)

- **Mute / Audio Controls**: tick *Mute All*, hoặc thêm đoạn trong Segments Manager để chỉ tắt tiếng các đoạn đó. *Smart Mute* tự tìm đoạn có tiếng nói (chỉnh ngưỡng, thời lượng tối thiểu và padding). *Beep* thay phần bị tắt bằng tiếng bíp. Bấm 🚀 (`_smart_mute`).
- **Volume (dB)**: kéo thanh trượt hoặc gõ giá trị từ 0.001 đến 30 dB. Chỉ tăng, và bộ giới hạn chặn đỉnh âm thanh không bị méo, nên video đã to có thể tăng ít hơn số bạn gõ. Bấm 🔊 (`_vol`).
- **Audio Fix**: *Prevent GIF* thêm một track audio im lặng; *Replace with audio* dùng file bạn chọn (lặp lại nếu ngắn hơn video). Bấm 🎞️. Telegram biến video không có tiếng thành GIF, đó là lý do có chức năng này. Hình ảnh được sao chép, không mã hoá lại.

## 5. Crop Video

![Tab Crop Video](images/crop.png)

Kéo khung crop trên khung xem trước, hoặc gõ chính xác X, Y, chiều rộng, chiều cao. Thước hiện kích thước video và tô sáng vùng crop. ↩️ đặt lại khung, ✂️ crop (`_cropped`).

## 6. Resize & Rotate

![Tab Resize & Rotate](images/resize-rotate.png)

- **Resize**: đặt rộng và cao (🔒 *Keep Ratio* giữ tỉ lệ), bấm 📐 (`_resized`).
- **Rotate**: chọn 90°, 180°, 270° hoặc lật. 👁️ xem trước, 🔄 áp dụng (`_rotated`).
- **Speed up / Slow down**: chọn hướng và tốc độ video. Tick *Speed audio too* để audio chạy theo video, bỏ tick để đặt tốc độ audio riêng. fps đầu ra bằng fps gốc nhân tốc độ (trong khoảng 1 đến 60), hoặc tự đặt. Bấm ⏩.
- **Cắt nhiều đoạn**: giữ phần đầu của mỗi chu kỳ rồi ghép các đoạn lại. *Độ dài đoạn giữ lại (giây)* là phần được giữ ở đầu mỗi chu kỳ (mặc định 1), *Lặp lại mỗi (giây)* là độ dài chu kỳ, tính từ đầu đoạn giữ lại này đến đầu đoạn kế tiếp (mặc định 5). Ví dụ 2 và 10: giữ 2 giây trong mỗi 10 giây. Timeline hiện trước kết quả: phần bị bỏ được tô tối, một gạch mờ đánh dấu đầu mỗi đoạn giữ lại. Độ dài giữ lại phải nhỏ hơn chu kỳ, nếu không sẽ có thông báo và nút bị khoá. Bấm ✂️ (`_cut2s_every10s`). Video mã hoá lại theo bitrate gốc, audio sang AAC.

## 7. Subtitle

![Tab Subtitle](images/subtitle.png)

- **Nhập văn bản**: ➕ thêm một dòng tại vị trí đang phát, nằm phía trên dòng đang chọn. Sửa thời gian bắt đầu, kết thúc và chữ bên dưới bảng (⏱️ lấy thời gian đang phát). Bấm đúp vào ô để sửa.
- **Mở file**: chọn `.srt` hoặc `.vtt`; các dòng điền vào cùng bảng và vẫn sửa được.
- **Phụ đề tự động**: app tự viết phụ đề từ lời nói trong video. Xem [Phụ đề tự động](#phụ-đề-tự-động-tạo-phụ-đề-từ-giọng-nói) bên dưới.
- **Kiểu chữ** (của dòng đang chọn): font, cỡ (% chiều cao video), màu, viền và nền chữ (chọn màu rồi chỉnh độ đậm; 0 = tắt). Kéo chữ trên khung xem trước để đặt vị trí. Dòng mới lấy kiểu đang hiện trên màn hình; *Áp kiểu này cho tất cả các dòng* áp kiểu cho mọi dòng (giữ nguyên vị trí).
- **Từng chữ**: tô màu từng chữ khi được đọc, bằng *Màu chữ đang đọc*. Áp dụng cho mọi dòng và cần các dòng từ Phụ đề tự động.
- Bấm 🎬 (cạnh số dòng) để ghi phụ đề vào video mới `<tên>_sub.mp4`. Bước này mã hoá lại video với bitrate video gốc; âm thanh được copy nguyên.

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

## 8. Manual Keyframes Watermark

![Tab Manual Keyframes Watermark: một layer chữ và một vùng pixelate (khung đỏ)](images/keyframes.png)

Chữ, ảnh và vùng làm nhòe di chuyển, đổi cỡ, xoay, nghiêng hoặc mờ dần theo thời gian, như keyframe trong phần mềm dựng video.

**Layer**

- 🅣 thêm layer chữ, 🖼️ layer ảnh, ▦ vùng pixelate, đều tại vị trí đang phát. Chúng hiện đến hết video, trừ khi bạn đặt *Show from / to*.
- Danh sách layer chọn layer đang sửa và thứ tự chồng lớp.
- ✂️ xoá layer từ vị trí playhead trở đi (trước đó vẫn hiện); 🗑️ xoá cả layer.

**Keyframe**

1. Đưa playhead tới một thời điểm, rồi kéo layer trên khung xem trước (hoặc gõ X, Y, Size, Rotation, Opacity). Một keyframe được tạo tại đó. Bấm mà không đổi gì thì không tạo.
2. Giữa hai keyframe, layer trượt mượt. Di chuyển playhead để xem.
3. Thanh hiện một hình thoi cho mỗi keyframe (màu đỏ khi playhead đang đứng trên nó) của layer đang chọn. ⏮️ / ⏭️ nhảy tới keyframe trước / sau. Nút ◆ thêm keyframe; khi đang đứng trên keyframe nó đổi thành ◇ và xoá keyframe đó. Layer luôn còn lại.
4. Ô chọn cạnh các nút keyframe đặt kiểu nội suy của layer, áp dụng ngay: **Linear** (đều), **Discrete** (nhảy tại mỗi keyframe), **Smooth** (đường cong mượt).

**Hoàn tác**: `Ctrl+Z` bỏ thay đổi vừa làm trên các layer (thêm, xoá, di chuyển, keyframe, số đã gõ, bám theo mặt), tối đa 100 bước; `Ctrl+Shift+Z` làm lại. Mở video khác thì các bước này bị xoá.

**Vùng pixelate (▦)**

- Khung đỏ trên khung xem trước: kéo để di chuyển, kéo góc để đổi cỡ, kéo ngay ngoài góc để xoay (`Shift`: từng nấc 15°); kích thước hiện trong khung. X, Y, Width, Height và Rotation có keyframe như layer khác.
- Khi thêm, một cửa sổ nhỏ hỏi **Block Size X / Y** (độ thô của mosaic) và kiểu nội suy. Không đổi được sau đó: xoá vùng rồi thêm lại.
- Block Size chỉ hiện khi đang chọn vùng pixelate.
- **Bám theo mặt (🙂)**: đưa playhead tới chỗ mặt xuất hiện, kéo vùng lại gần mặt đó rồi bấm 🙂 trong *Layer Properties* (bấm lần nữa để dừng). Từ playhead đến hết vùng, app tự tạo keyframe vị trí, kích thước và góc xoay để vùng nằm trên khuôn mặt đó, kiểu nội suy chuyển thành Linear. Keyframe cũ sau playhead bị thay thế (app hỏi trước). Hãy phát video để kiểm tra; log báo khi không thấy mặt quá một giây.

**Xuất**: bấm 🎬 (nút cuối của hàng keyframe). Các layer được vẽ từng khung hình vào `<tên>_kf.mp4`. Bước này mã hoá lại video, và chậm hơn khi có nhiều layer chuyển động.

## 9. Sau khi xử lý xong

- File mới được nạp ngay ở tab đang mở, và ở các tab khác khi bạn mở chúng (có vòng xoay). Các ô nhập của công cụ vừa chạy được đặt lại để bạn làm tiếp ở tab khác.
- Một cửa sổ hỏi có xoá file gốc không (có thể kèm dữ liệu dự án). File được chuyển vào **thùng rác hệ thống**, không bị xoá hẳn. Tick *Remember my choice* để không bị hỏi nữa; **Clear Cache** để hỏi lại.
- Video hiện tại **không** bị thay sau: Basic Cut xuất từng file riêng, snapshot, hoặc khi bạn đã mở video khác trong lúc chờ.
- Tác vụ đang chạy hiện ngay trên nút của nó và không thể chạy hai lần.
- Đóng app khi đang xử lý sẽ hỏi xác nhận, dừng FFmpeg và xoá các file ghi dở.

## 10. File đầu ra

Được ghi cạnh video gốc; đa số công cụ tự thêm số khi file đã có. Bản cắt ghép, Watermark, Smart Mute, Crop, Resize và Rotate dùng tên cố định nên ghi đè file của lần chạy trước: muốn giữ bản cũ thì đổi tên trước.

| Công cụ | Đầu ra |
| --- | --- |
| Cắt lossless, từng file | `<tên>_<n>_<start>_<end>.mp4` |
| Cắt lossless, ghép | `<tên>_merged.mp4` |
| Smart Cut | `<tên>_seg<n>_<start>_<end>.mp4` / `<tên>_smartcut_merged.mp4` |
| Advance Watermark & AI | `<tên>_watermark_output.mp4` |
| Smart Mute | `<tên>_smart_mute.mp4` |
| Volume | `<tên>_vol.mp4` |
| Crop / Resize / Rotate | `_cropped` / `_resized` / `_rotated` |
| Cắt nhiều đoạn | `_cut2s_every10s` (theo số bạn nhập) |
| Subtitle | `<tên>_sub.mp4` |
| Keyframe watermark | `<tên>_kf.mp4` |

## 11. File dự án và cài đặt đã lưu

- Công việc được tự động lưu vào `<tên_video>.json` cạnh video và khôi phục khi mở lại video. File giữ các đoạn, lớp phủ, dòng phụ đề cùng kiểu chữ, và các layer keyframe.
- Câu trả lời đã nhớ (`delete_original.json`) và ngôn ngữ (`language.json`) nằm ở `%LOCALAPPDATA%\minilossless\` (Windows), `~/.cache/minilossless/` (Linux) hoặc `~/Library/Caches/minilossless/` (macOS).
- Nếu app đơ hoặc crash, nó ghi `diagnostics.log` vào thư mục đó (app đơ được ghi sau khoảng 8 giây). Hãy đính kèm file này khi báo lỗi.

## 12. Bàn phím và chuột

| Điều khiển | Tác dụng | Ở đâu |
| --- | --- | --- |
| `Space` | Phát / tạm dừng | Basic Cut, Audio Processing |
| `[` / `]` | Đặt điểm đầu / cuối đoạn | Basic Cut, Audio Processing |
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
- **Kết quả trông sai**: đọc Global Log Console, ở đó có thông báo của FFmpeg.
- **Báo lỗi**: mở issue tại <https://github.com/apacheservices68/minilossless/issues> kèm phiên bản, các bước, log và `diagnostics.log`.
