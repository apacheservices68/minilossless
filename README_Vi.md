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
- [Lịch sử thay đổi](docs/CHANGELOG.md)
- [Tài liệu người dùng](docs/DOCUMENTATION_Vi.md)
- [Lệnh FFmpeg app dùng](docs/FFMPEG-COMMANDS.md) · [Lỗi đã biết](docs/KNOWN-ISSUES.md) · [Bộ test](docs/TESTING.md)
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
- Bấm đúp vào ô trong bảng để sửa; kéo một dòng để chuyển cả dòng sang vị trí khác; thời gian của một dòng chỉ đổi khi bạn tự sửa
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

Mở video bằng 📂, chọn tab theo việc cần làm rồi chạy export. Rê chuột vào nút để xem tên. Hướng dẫn từng bước kèm hình ở **[DOCUMENTATION_Vi.md](docs/DOCUMENTATION_Vi.md)**.

| Tôi muốn | Tóm tắt |
| --- | --- |
| [Cắt, ghép không mã hoá lại](docs/DOCUMENTATION_Vi.md#2-basic-cut--main) | `[` và `]` đánh dấu đoạn, ➕ thêm, ⚡ xuất |
| [Chèn chữ, ảnh, làm mờ AI](docs/DOCUMENTATION_Vi.md#3-advance-watermark--ai) | thêm lớp hoặc bộ lọc, bấm 🚀 |
| [Tắt tiếng, tăng âm lượng](docs/DOCUMENTATION_Vi.md#4-audio-processing) | tắt từng đoạn, Smart Mute, âm lượng, Audio Fix |
| [Crop](docs/DOCUMENTATION_Vi.md#5-crop-video) | kéo khung, bấm ✂️ |
| [Đổi kích thước, xoay, tốc độ, cắt nhiều đoạn](docs/DOCUMENTATION_Vi.md#6-resize--rotate) | đặt giá trị rồi áp dụng |
| [Làm phụ đề](docs/DOCUMENTATION_Vi.md#7-subtitle) | gõ, mở file hoặc Phụ đề tự động, rồi 🎬 |
| [Chữ, ảnh, pixelate chuyển động](docs/DOCUMENTATION_Vi.md#8-manual-keyframes-watermark) | thêm layer, di chuyển ở các thời điểm, 🎬 |
| [Khi gặp sự cố](docs/DOCUMENTATION_Vi.md#14-xử-lý-sự-cố) | xem log console và `diagnostics.log` |

**Phụ đề tự động** viết phụ đề tiếng Việt từ lời nói và tô màu chữ đang được đọc ([hướng dẫn](docs/DOCUMENTATION_Vi.md#phụ-đề-tự-động-tạo-phụ-đề-từ-giọng-nói)).

![Kết quả: chữ đang đọc được tô màu](docs/images/auto-caption-result.png)

## Cách dùng

1. Mở một video.
2. Chọn tab theo việc cần làm:

| Tab                     | Công dụng                                          |
| ----------------------- | -------------------------------------------------- |
| Basic Cut / Main        | Cắt, ghép, track, chụp khung hình, watermark nhanh |
| Advance Watermark & AI  | Chữ chèn, làm mờ khuôn mặt, làm mờ hậu cảnh        |
| Audio Processing        | Tắt tiếng theo đoạn, Smart Mute, bíp, tăng âm lượng |
| Crop Video              | Cắt khung hình                                     |
| Resize & Rotate         | Đổi độ phân giải, hướng, tốc độ video; cắt nhiều đoạn |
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
