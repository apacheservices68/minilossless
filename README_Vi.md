<!-- Author: Banh Vinh (@apacheservices68) -->

# Mini LosslessCut

[English](README.md) | **Tiếng Việt**

Bộ công cụ video trên desktop: cắt và ghép lossless, chèn watermark, crop, tắt tiếng và làm mờ bảo vệ quyền riêng tư bằng AI. Xây dựng bằng **PyQt6** và **FFmpeg**.

[![Latest release](https://img.shields.io/github/v/release/apacheservices68/minilossless)](https://github.com/apacheservices68/minilossless/releases/latest)
[![Build](https://github.com/apacheservices68/minilossless/actions/workflows/release.yml/badge.svg)](https://github.com/apacheservices68/minilossless/actions/workflows/release.yml)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-blue)

## Mục lục

- [Tải về](#tải-về)
- [Tính năng](#tính-năng)
- [Hướng dẫn sử dụng](#hướng-dẫn-sử-dụng)
- [Cách dùng](#cách-dùng)
- [Lịch sử thay đổi](CHANGELOG.md)
- [Tài liệu người dùng](DOCUMENTATION_Vi.md)
- [Phím tắt và thao tác chuột](#phím-tắt-và-thao-tác-chuột)
- [File và dữ liệu của bạn](#file-và-dữ-liệu-của-bạn)
- [Chạy từ mã nguồn](#chạy-từ-mã-nguồn)
- [Công nghệ sử dụng](#công-nghệ-sử-dụng)
- [Đóng góp](#đóng-góp)

## Tải về

Lấy bản build mới nhất tại **[trang Releases](https://github.com/apacheservices68/minilossless/releases/latest)**.

| Nền tảng       | Gói tải                       | Cách chạy                              |
| -------------- | ----------------------------- | -------------------------------------- |
| Windows 64-bit | `minilossless-win64.zip`      | Giải nén rồi chạy `minilossless.exe`   |
| Linux 64-bit   | `minilossless-linux64.tar.gz` | Giải nén rồi chạy `./minilossless`     |

Gói tải đã kèm FFmpeg và các model AI. GPU NVIDIA là tuỳ chọn, dùng để tăng tốc phần cứng (CUDA / NVENC).

## Tính năng

### Cắt và ghép

- Xuất các đoạn cắt lossless, không re-encode
- Chế độ Smart Cut (cắt chính xác) khi cần đúng điểm cắt
- Xuất mỗi đoạn thành một file riêng, hoặc ghép thêm thành một file
- Ghép nhiều video cùng định dạng mà không re-encode
- Timeline theo đoạn, có vạch keyframe, zoom và kéo mép đoạn

### Track và chụp khung hình

- Bật/tắt từng track video, audio và sửa metadata của track
- Bỏ audio chỉ với một cú bấm
- Chụp khung hình hiện tại ra JPG hoặc PNG, tuỳ chỉnh mẫu tên file

### Watermark và chữ chèn

- Watermark bằng chữ hoặc ảnh tại các vị trí định sẵn
- Nhiều lớp chữ, chỉnh được cỡ, góc xoay, độ mờ, màu chữ và viền (thanh độ dày, màu viền hoặc bỏ viền), đặt trực tiếp trên khung xem trước
- Watermark bằng ảnh (PNG, JPG, WEBP hoặc BMP, tối đa 5 MB) với free transform kiểu Photoshop: di chuyển, đổi kích thước, xoay, kéo giãn, làm nghiêng và phối cảnh; nút ❓ giải thích các thao tác

### Bộ lọc AI bảo vệ quyền riêng tư

- Làm mờ khuôn mặt: Gaussian, pixelate, box blur hoặc che kín
- Vùng mờ hình vuông hoặc elip, hoặc thay khuôn mặt bằng ảnh
- Làm mờ hậu cảnh
- Tuỳ chọn tăng tốc CUDA

### Xử lý âm thanh

- Tắt tiếng toàn bộ video hoặc chỉ các đoạn đã chọn
- Smart Mute: tự phát hiện giọng nói, chỉnh được ngưỡng, thời lượng tối thiểu và khoảng đệm
- Tuỳ chọn thay đoạn tắt tiếng bằng tiếng bíp
- Tăng âm lượng từ 0.001 đến 30 dB, kéo thanh trượt hoặc nhập số dB (giữ nguyên video, chỉ mã hoá lại âm thanh)
- Audio Fix: thêm track im lặng hoặc thay âm thanh, để Telegram không biến video không tiếng thành GIF

### Crop, đổi kích thước và xoay

- Vùng crop tương tác, chỉnh trên khung xem trước hoặc nhập đúng vị trí và kích thước
- Đổi kích thước, có thể khoá tỷ lệ khung hình
- Xoay, xem trước rồi mới áp dụng
- Tăng hoặc giảm tốc độ video, có thể chỉnh riêng tốc độ audio và fps (dùng GPU nếu có)

### Phụ đề

- Nhập từng dòng phụ đề với thời gian bắt đầu và kết thúc (hoặc lấy theo vị trí đang phát), hoặc mở file `.srt` / `.vtt`
- Mỗi dòng một kiểu chữ riêng: phông, cỡ, màu chữ, màu viền, in đậm, nền chữ (màu và độ đậm); nút *Áp kiểu này cho tất cả các dòng* áp kiểu cho mọi dòng
- **Phụ đề tự động** (tiếng Việt): nhận dạng giọng nói trong video và điền vào bảng các dòng có thời gian (faster-whisper + PhoWhisper); **Từng chữ** tô màu chữ đang được đọc, như karaoke
- Bấm đúp vào ô trong bảng để sửa; kéo một dòng để chuyển nội dung của nó sang khung thời gian khác
- Kéo chữ trên khung xem trước để đặt vị trí tự do; vị trí lưu theo tỉ lệ khung hình
- Chèn cứng vào video mới (mã hoá lại, dùng GPU khi có)

### Watermark keyframe thủ công

- Layer chữ và ảnh thay đổi theo thời gian giống keyframe của Kdenlive: di chuyển, đổi cỡ, xoay, méo và mờ dần, layer tự trượt mượt giữa các keyframe
- Mỗi layer có thanh keyframe với hình thoi cho từng keyframe, nút keyframe trước / thêm hoặc xóa / sau, và khoảng hiển thị
- Kéo layer trên khung xem trước, hoặc gõ giá trị, ở một thời điểm mới thì tạo keyframe tại đó; xóa keyframe không xóa layer
- Dùng lại các tay kéo biến đổi tự do của tab Watermark; tab đó không bị thay đổi
- ▦ thêm vùng làm nhòe (pixelate): khung đỏ trên khung xem trước, kéo và đổi cỡ được (kích thước hiện trong khung), di chuyển và đổi cỡ giữa các keyframe. Block Size X / Y và kiểu nội suy được hỏi một lần khi thêm, không đổi được sau đó (xóa rồi thêm lại)
- Xuất từng frame ra video mới (mã hoá lại, dùng GPU khi có); các layer được lưu trong file dự án

### Làm việc liên tục

- Xử lý xong, video kết quả thay video hiện tại ở mọi tab và các ô nhập liên quan được reset, để bạn làm tiếp ở tab khác
- Video chỉ được nạp vào player của tab khi bạn mở tab đó (lần đầu, hoặc khi tab còn giữ video cũ, sẽ hiện vòng xoay khoảng một giây); tab đang mở nạp ngay, tab đã có đúng video hiện tại thì giữ nguyên. Nhờ vậy app nhẹ hơn: chỉ mở tab Basic thì dùng khoảng một phần ba bộ nhớ và luồng
- Ứng dụng hỏi có xoá file gốc không, kèm tuỳ chọn xoá dữ liệu dự án; có thể ghi nhớ câu trả lời
- Nút **Xóa cache** (Clear Cache, góc trên bên phải) xoá câu trả lời đã ghi nhớ và đặt lại ngôn ngữ đã lưu
- Tác vụ đang chạy hiển thị ngay trên nút và không bị khởi chạy hai lần
- Đóng ứng dụng khi đang xử lý sẽ hỏi xác nhận, dừng FFmpeg và xoá file ghi dở; đóng video cũng huỷ tác vụ của nó

### Ngôn ngữ

- Tiếng Anh và tiếng Việt; chọn ở lần mở đầu tiên (đóng hộp thoại thì dùng tiếng Anh)
- Nút 🌐 (góc trên bên phải) đổi ngôn ngữ: ứng dụng đề nghị khởi động lại, hoặc nếu đang xử lý thì áp dụng ở lần mở sau
- Trên Linux và macOS, ứng dụng khởi động lại trong cùng tiến trình, nên terminal đã mở ứng dụng vẫn chờ đến khi bạn tắt hẳn
- **Xóa cache** cũng đưa ngôn ngữ đã lưu về tiếng Anh, có hiệu lực ở lần mở sau

### File dự án

- Công việc được tự động lưu vào `<tên_video>.json` cạnh video và khôi phục khi mở lại video
- Các dòng phụ đề và kiểu chữ của từng dòng (cả vị trí) cũng được lưu ở đó, trong khoá `subtitles`
- Các layer và keyframe của tab keyframe được lưu trong khoá `keyframe_watermarks`

<!--
# 12052026 Adding a feature:
# 12052026 - Extends an existing area: add one bullet under its "###" heading.
# 12052026 - New area: add a new "###" section above this comment. The table of contents does not need to change.
# 12052026 - New shortcut: add one row to the controls table.
# 12052026 - Keep README.md and README_Vi.md in sync.
-->

## Hướng dẫn sử dụng

App không có hướng dẫn bên trong, nên đây là bản tóm tắt (hướng dẫn đầy đủ ở [DOCUMENTATION_Vi.md](DOCUMENTATION_Vi.md)). Mọi nút chỉ hiện biểu tượng: **rê chuột vào để xem tên nút**. Tiến trình và lỗi hiện ở **Global Log Console** góc dưới bên phải.

### 1. Mở video

Bấm 📂 ở khung **Video Input Source** trên cùng của bất kỳ tab nào. Mọi tab dùng chung một video. Bấm `Ctrl+W` (`Cmd+W`) để đóng video.

### 2. Cắt không mã hoá lại (Basic Cut / Main)

1. Phát video, bấm `[` tại chỗ bắt đầu và `]` tại chỗ kết thúc (hoặc dùng 🟢[ và ]🔴, hoặc gõ thời gian vào ô Start / End).
2. Bấm ➕ để thêm đoạn. Chọn một đoạn rồi dùng ✏️ để sửa hoặc 🗑️ để xoá. Kéo mép đoạn trên timeline để chỉnh cho chuẩn.
3. Bấm ⚡ để xuất. Chọn xuất *từng file riêng*, hoặc *ghép* thành một file, và bật Smart Cut khi cần cắt đúng điểm.
4. **Ghép** (🔗): chọn các file cùng định dạng, sắp thứ tự, app tự kiểm tra có tương thích không.
5. **Tracks**: bật/tắt track video, audio và sửa metadata. **Keep audio** bật/tắt việc bỏ audio.
6. 📸 chụp khung hình hiện tại thành ảnh.

Mẹo: cắt lossless chỉ bắt đầu được ở keyframe (các vạch trên timeline). Cần đúng từng khung hình thì dùng Smart Cut. Đoạn lossless không có keyframe bên trong sẽ bắt đầu từ keyframe ngay trước điểm đầu, nên có thể dài hơn đoạn đã chọn.

### 3. Watermark, chữ và làm mờ AI (Advance Watermark & AI)

1. ➕ thêm chữ: gõ nội dung, chỉnh cỡ, góc xoay, độ mờ, màu và viền. Kéo trên khung xem trước để di chuyển.
2. 🖼️ thêm ảnh watermark. Bấm ❓ để xem cách di chuyển, đổi cỡ, xoay và làm méo.
3. Ở **AI Filters** chọn làm mờ khuôn mặt, làm mờ hậu cảnh hoặc cả hai, và kiểu làm mờ. CUDA được dùng nếu có.
4. Bấm 🚀 để render. Bước này mã hoá lại video.

### 4. Âm thanh (Audio Processing)

- **Mute / Audio Controls**: tick *Mute All*, hoặc thêm đoạn trong Segments Manager để chỉ tắt tiếng các đoạn đó. *Smart Mute* tự tìm giọng nói (chỉnh ngưỡng, thời lượng tối thiểu, khoảng đệm); *Beep* thay đoạn tắt tiếng bằng tiếng bíp. Bấm 🚀.
- **Volume (dB)**: kéo thanh trượt hoặc gõ giá trị từ 0.001 đến 30 dB, rồi bấm 🔊. Chỉ tăng âm lượng; kết quả lưu thành `<tên>_vol`.
- **Audio Fix**: *Prevent GIF* thêm track im lặng, *Replace with audio* dùng file bạn chọn (lặp lại nếu ngắn hơn video). Bấm 🎞️. Telegram biến video không có tiếng thành GIF, đó là lý do có chức năng này.

### 5. Crop (Crop Video)

Kéo khung crop trên khung xem trước, hoặc nhập đúng vị trí và kích thước. Thước hiện kích thước video và tô sáng vùng crop. ↩️ để đặt lại, ✂️ để xử lý.

### 6. Đổi kích thước, xoay, tốc độ (Resize & Rotate)

- **Resize**: đặt kích thước (khoá tỉ lệ để giữ hình dạng), bấm 📐.
- **Rotate**: 👁️ xem trước, 🔄 áp dụng.
- **Speed up & Slow down**: chọn hướng và tốc độ video. Tick *Speed audio too* để chỉnh tốc độ audio riêng. Fps ra bằng fps gốc nhân tốc độ nếu bạn không đặt. Bấm ⏩.

### 7. Phụ đề (Subtitle)

- **Nhập văn bản**: ➕ thêm một dòng tại vị trí đang phát; sửa thời gian bắt đầu, kết thúc và nội dung ở khối bên dưới bảng (⏱️ lấy thời gian đang phát).
- **Mở file**: chọn file `.srt` hoặc `.vtt`; các dòng được nạp vào cùng bảng và vẫn sửa được.
- **Phụ đề tự động**: app tự viết phụ đề từ lời nói, xem bên dưới.
- Chọn một dòng rồi đặt phông, cỡ chữ (% chiều cao video), màu, viền và nền chữ (chọn màu rồi chỉnh độ đậm), kéo chữ trên khung xem trước để đặt vị trí. Dòng mới lấy kiểu đang hiện trên màn hình; *Áp kiểu này cho tất cả các dòng* áp kiểu cho mọi dòng.
- Tick **Từng chữ** (và chọn màu) để tô màu từng chữ khi được đọc; áp dụng cho mọi dòng và cần các dòng từ Phụ đề tự động.
- Bấm 🎬 (cạnh số dòng) để chèn phụ đề vào video mới có hậu tố `_sub`. Bước này mã hoá lại video.

#### Phụ đề tự động: tạo phụ đề từ giọng nói

App nghe video, viết lời nói tiếng Việt thành các dòng có thời gian và có thể tô màu chữ đang được đọc.

![Phụ đề tự động trong tab Phụ đề](docs/images/auto-caption-vi.png)

1. Làm một lần: tạo model giọng nói ([Windows, Linux, macOS](DOCUMENTATION_Vi.md#bước-1-cài-model-giọng-nói-làm-một-lần); gói tải về không kèm model).
2. Tab Phụ đề → **Phụ đề tự động** → gõ từ gợi ý nếu muốn → **Tạo phụ đề tự động**.
3. Sửa chữ sai trong bảng, chọn kiểu chữ, tick **Từng chữ** nếu thích.
4. Bấm 🎬 để ghi vào video.

![Kết quả: chữ đang đọc được tô màu](docs/images/auto-caption-result.png)

Hướng dẫn đầy đủ: [Phụ đề tự động](DOCUMENTATION_Vi.md#phụ-đề-tự-động-tạo-phụ-đề-từ-giọng-nói).

### 8. Watermark keyframe (Manual Keyframes Watermark)

- 🅣 thêm layer chữ, 🖼️ thêm layer ảnh tại vị trí đang phát; chúng hiện đến hết video.
- Đưa playhead tới thời điểm khác, rồi kéo layer trên khung xem trước (hoặc gõ X, Y, Size, Rotation, Opacity): một keyframe được tạo tại đó (bấm mà không đổi gì thì không tạo) và layer trượt mượt giữa các keyframe.
- Thanh keyframe có một hình thoi cho mỗi keyframe (màu đỏ khi playhead đang đứng trên nó). ⏮️ / ⏭️ nhảy tới keyframe trước / sau; nút ◆ thêm keyframe và đổi thành ◇ để xóa keyframe đang đứng. Layer vẫn còn.
- Thanh luôn giữ các hình thoi của layer đang chọn. *Show from / to* đặt thời gian layer được hiện. ✂️ xóa layer từ vị trí playhead trở đi (trước đó vẫn hiện); 🗑️ xóa cả layer.
- ▦ thêm vùng pixelate (khung đỏ kéo và đổi cỡ được, kích thước hiện trong khung). Một cửa sổ nhỏ hỏi Block Size X / Y và kiểu nội suy một lần; muốn đổi thì xóa vùng rồi thêm lại. Vùng này cũng chạy theo keyframe như layer khác.
- Ô chọn cạnh các nút keyframe đặt cách layer chuyển giữa hai keyframe: *Linear* (đều), *Discrete* (nhảy tại mỗi keyframe) hoặc *Smooth* (đường cong mượt). Áp dụng ngay khi chọn.
- Bấm 🎬 (nút cuối của hàng keyframe) để vẽ các layer vào video mới có hậu tố `_kf`. Bước này mã hoá lại video, và chậm hơn khi có nhiều layer chuyển động.

### 9. Sau khi xử lý

File mới được nạp ngay ở tab đang mở, và ở các tab khác khi bạn mở chúng (có vòng xoay). Một cửa sổ hỏi có xoá file gốc không (file đi vào thùng rác hệ thống); tick *Remember my choice* để khỏi hỏi lại, và dùng **Clear Cache** để hỏi lại. File ra nằm cạnh file nguồn với hậu tố như `_vol`, `_nogif`, `_smart_mute`, và không bao giờ ghi đè file đã có.

### Khi gặp sự cố

- Bấm nút mà không có gì xảy ra: có thể đang có một tác vụ chạy (nút hiện tiến trình). Chờ, hoặc đóng video bằng `Ctrl+W` để huỷ.
- Tab còn hiện thời gian của video đã đóng: cập nhật lên 1.0.34 trở lên (trước đó phải nhấn `Ctrl+W` lần thứ hai mới hết).
- Kết quả không đúng: xem log console, và đính kèm `diagnostics.log` khi báo lỗi.

## Cách dùng

1. Mở một video.
2. Chọn tab theo việc cần làm:

| Tab                     | Công dụng                                          |
| ----------------------- | -------------------------------------------------- |
| Basic Cut / Main        | Cắt, ghép, track, chụp khung hình, watermark nhanh |
| Advance Watermark & AI  | Chữ chèn, làm mờ khuôn mặt, làm mờ hậu cảnh        |
| Audio Processing        | Tắt tiếng theo đoạn, Smart Mute, bíp, tăng âm lượng |
| Crop Video              | Cắt khung hình                                     |
| Resize & Rotate         | Đổi độ phân giải hoặc hướng video                  |
| Subtitle                | Nhập hoặc mở phụ đề rồi chèn cứng vào video        |
| Manual Keyframes Watermark | Chữ và ảnh chuyển động hoặc mờ dần theo thời gian |

3. Chạy export. Tiến trình và thông báo hiện ở khung log.
4. Làm tiếp với video vừa xử lý, được tự động nạp vào.

Video hiện tại **không** bị thay trong các trường hợp:

- Tab Basic Cut xuất ra **các file riêng** (chỉ *cắt và ghép* mới chuyển sang kết quả)
- Chụp khung hình
- Còn tác vụ khác đang chạy, hoặc bạn đã mở video khác trong lúc đó

Ghép các file chọn bằng **Merge Videos...** sẽ nạp kết quả mà không hỏi xoá file nào.

## Phím tắt và thao tác chuột

| Thao tác            | Chức năng                    | Phạm vi                     |
| ------------------- | ---------------------------- | --------------------------- |
| `Space`             | Phát / tạm dừng              | Basic Cut, Audio Processing |
| `[` / `]`           | Đặt điểm đầu / cuối của đoạn | Basic Cut, Audio Processing |
| `←` / `→`           | Tua 5 giây                   | Các trình phát video        |
| `↑` / `↓`           | Tăng / giảm âm lượng         | Các trình phát video        |
| `Ctrl+W` / `Cmd+W`  | Đóng video, dừng tác vụ      | Toàn ứng dụng               |
| Lăn chuột           | Zoom timeline                | Timeline theo đoạn          |
| `Shift` + lăn chuột | Cuộn timeline                | Timeline theo đoạn          |
| Kéo mép đoạn        | Chỉnh điểm đầu / cuối        | Timeline theo đoạn          |

## File và dữ liệu của bạn

- File gốc bị xoá được chuyển vào **thùng rác hệ thống**, không xoá vĩnh viễn
- Dữ liệu dự án là file `<tên_video>.json` cạnh video
- Câu trả lời đã ghi nhớ (`delete_original.json`) và ngôn ngữ (`language.json`) được lưu tại:

| Nền tảng | Thư mục                       |
| -------- | ----------------------------- |
| Windows  | `%LOCALAPPDATA%\minilossless\` |
| Linux    | `~/.cache/minilossless/`      |
| macOS    | `~/Library/Caches/minilossless/` |

### Log chẩn đoán

Khi app bị đơ hoặc crash, nó ghi stack của mọi thread vào file `diagnostics.log` trong thư mục ở trên
(lỗi đơ được ghi sau khoảng 8 giây, nên hãy chờ khoảng 10 giây rồi mới Force Quit). Hãy đính kèm file này khi
báo lỗi. Các lỗi không được bắt cũng được ghi vào đó. Log vượt 1 MB sẽ được chuyển thành `diagnostics.log.1`.
Trên Linux và macOS có thể chạy `kill -USR1 <pid>` để ghi stack ngay khi cần.

## Chạy từ mã nguồn

Cần Python 3.10. FFmpeg được lấy từ `assets/bin/` hoặc từ `PATH`.

```bash
git clone https://github.com/apacheservices68/minilossless.git
cd minilossless
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt -r requirements-test.txt
python main.py
```

Gói phát hành cho Windows và Linux được GitHub Actions build khi push tag `v*`.

### Bản dịch

Chuỗi gốc viết bằng tiếng Anh, bọc trong `_()` (gettext). Sau khi thêm hoặc sửa chuỗi, chạy `./scripts/i18n.sh`, dịch các `msgstr` mới trong `assets/locales/vi/LC_MESSAGES/app.po`, chạy lại rồi commit file `.po` và `.mo`.

## Công nghệ sử dụng

[Python](https://www.python.org/) · [PyQt6](https://pypi.org/project/PyQt6/) · [FFmpeg](https://ffmpeg.org/) · [OpenCV](https://opencv.org/) · [MediaPipe](https://github.com/google-ai-edge/mediapipe) · [ONNX Runtime](https://onnxruntime.ai/) · [Silero VAD](https://github.com/snakers4/silero-vad)

## Đóng góp

Chào mừng báo lỗi và đề xuất tính năng tại [Issues](https://github.com/apacheservices68/minilossless/issues).

Với pull request:

- Code giao diện đặt trong `app/ui/`, xử lý media trong `app/services/`, code AI trong `app/ai/`
- Tác vụ nặng chạy trong worker nền để giao diện không bị đơ
- Thêm test trong `tests/` và chạy `./run_tests.sh` (Windows: `run_tests.bat`)
- Ghi tính năng mới vào mục [Tính năng](#tính-năng)
