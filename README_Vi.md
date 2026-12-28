<!-- Author: Banh Vinh (@apacheservices68) -->

<img src="assets/icons/app.png" width="96" alt="Icon Mini LosslessCut">

# Mini LosslessCut

[English](README.md) | **Tiếng Việt**

Bộ công cụ video trên desktop: cắt và ghép lossless, chèn watermark, crop, tắt tiếng và làm mờ bảo vệ quyền riêng tư bằng AI. Xây dựng bằng **PyQt6** và **FFmpeg**.

![Giao diện mới (v2)](docs/images/v2/cut_vi.png)

[![Latest release](https://img.shields.io/github/v/release/apacheservices68/minilossless)](https://github.com/apacheservices68/minilossless/releases/latest)
[![Build](https://github.com/apacheservices68/minilossless/actions/workflows/release.yml/badge.svg)](https://github.com/apacheservices68/minilossless/actions/workflows/release.yml)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-blue)

## Mục lục

- [Tải về](#tải-về)
- [Hai giao diện](#hai-giao-diện)
- [Tài liệu hướng dẫn](#tài-liệu-hướng-dẫn)
- [Tính năng](#tính-năng)
- [Phím tắt và thao tác chuột](#phím-tắt-và-thao-tác-chuột)
- [File và dữ liệu của bạn](#file-và-dữ-liệu-của-bạn)
- [Chạy từ mã nguồn](#chạy-từ-mã-nguồn)
- [Công nghệ sử dụng](#công-nghệ-sử-dụng)
- [Đóng góp](#đóng-góp)
- [Lịch sử thay đổi](docs/CHANGELOG.md) · [Lệnh FFmpeg app dùng](docs/FFMPEG-COMMANDS.md) · [Lỗi đã biết](docs/KNOWN-ISSUES.md) · [Bộ test](docs/TESTING.md)

## Tải về

Lấy bản build mới nhất tại **[trang Releases](https://github.com/apacheservices68/minilossless/releases/latest)**.

| Nền tảng       | Gói tải                       | Cách chạy                              |
| -------------- | ----------------------------- | -------------------------------------- |
| Windows 64-bit | `minilossless-win64.zip`      | Giải nén rồi chạy `minilossless.exe`   |
| Linux 64-bit   | `minilossless-linux64.tar.gz` | Giải nén rồi chạy `./minilossless`     |
| macOS 15 trở lên, Apple Silicon (từ M1) | `minilossless-macos-arm64.dmg` | Mở file, kéo app vào Applications |

Trên Linux, chạy `./install-shortcut.sh` trong thư mục đã giải nén để thêm app và icon vào menu ứng dụng; `./install-shortcut.sh --remove` để gỡ ra.

Bản macOS còn mới: đã qua các bước kiểm tra tự động nhưng chưa được thử trên máy Mac thật. App chưa ký bằng chứng chỉ của Apple nên lần đầu mở macOS sẽ chặn: vào **System Settings > Privacy & Security**, bấm **Open Anyway**. Bản này không có Ổn định hình và xuất video bằng CPU. Không hỗ trợ Mac Intel.

Gói tải đã kèm FFmpeg và các model AI. GPU NVIDIA là tuỳ chọn, dùng để tăng tốc phần cứng (CUDA / NVENC).

## Hai giao diện

App mở giao diện mới (v2). Giao diện cũ (v1) đã tắt từ bản 1.0.51; file dự án của nó vẫn mở được.

| | v2 (mới) | v1 (cũ) |
| --- | --- | --- |
| Kiểu | Nền tối, kiểu trình dựng video, nút có chữ | Nền sáng, theo tab, nút biểu tượng |
| Cắt, ghép, watermark, làm mờ AI, âm thanh, crop, đổi cỡ, phụ đề, keyframe | ✅ | ✅ |
| **Dự án > Xuất gộp (Render)**: chỉnh sửa của mọi trang vào một file, nén một lần | ✅ | |
| Sóng âm, hoàn tác ở mọi trang, cài đặt xuất (chất lượng, H.265, độ phân giải) | ✅ | |
| Lọc ồn, chỉnh màu và fade, khung crop bám theo mặt, tìm viền đen, chia đều | ✅ | |
| Ghép video đứng với video ngang trong một khung | ✅ | |

| v2 | v1 |
| --- | --- |
| ![v2](docs/images/v2/ai-blur_vi.png) | ![v1](docs/images/v1/cut_vi.png) |

## Tài liệu hướng dẫn

Hướng dẫn từng bước, có ảnh chụp đánh số:

- **[Hướng dẫn giao diện mới (v2)](docs/DOCUMENTATION_V2_Vi.md)**
- **[Hướng dẫn cho Mac](docs/DOCUMENTATION_MACOS_Vi.md)**: cài đặt và từng trang, ảnh chụp trên macOS
- **[Hướng dẫn giao diện cũ (v1)](docs/DOCUMENTATION_Vi.md)**

| Tôi muốn | v2 | v1 |
| --- | --- | --- |
| Cắt, ghép không mã hoá lại | [Cắt](docs/DOCUMENTATION_V2_Vi.md#2-cắt) | [Cắt cơ bản](docs/DOCUMENTATION_Vi.md#2-cắt-cơ-bản--chính) |
| Chèn chữ, ảnh, làm mờ AI | [Watermark & AI](docs/DOCUMENTATION_V2_Vi.md#3-watermark--ai) | [Watermark nâng cao & AI](docs/DOCUMENTATION_Vi.md#3-watermark-nâng-cao--ai) |
| Tắt tiếng, tăng âm lượng, lọc ồn | [Âm thanh](docs/DOCUMENTATION_V2_Vi.md#4-âm-thanh) | [Xử lý âm thanh](docs/DOCUMENTATION_Vi.md#4-xử-lý-âm-thanh) |
| Crop | [Crop](docs/DOCUMENTATION_V2_Vi.md#5-crop) | [Crop video](docs/DOCUMENTATION_Vi.md#5-crop-video) |
| Đổi kích thước, xoay, đổi tốc độ | [Đổi cỡ & Xoay](docs/DOCUMENTATION_V2_Vi.md#6-đổi-cỡ-xoay-tốc-độ-màu) | [Đổi cỡ & Xoay](docs/DOCUMENTATION_Vi.md#6-đổi-cỡ--xoay) |
| Làm phụ đề | [Phụ đề](docs/DOCUMENTATION_V2_Vi.md#7-phụ-đề) | [Phụ đề](docs/DOCUMENTATION_Vi.md#7-phụ-đề) |
| Tạo phụ đề từ giọng nói (tiếng Việt) | [các bước giống nhau](docs/DOCUMENTATION_Vi.md#phụ-đề-tự-động-tạo-phụ-đề-từ-giọng-nói) | [Phụ đề tự động](docs/DOCUMENTATION_Vi.md#phụ-đề-tự-động-tạo-phụ-đề-từ-giọng-nói) |
| Chữ, ảnh, vùng mô-sắc chuyển động | [Keyframe](docs/DOCUMENTATION_V2_Vi.md#8-keyframe) | [Keyframe thủ công](docs/DOCUMENTATION_Vi.md#8-watermark-keyframe-thủ-công) |
| Làm nhiều việc trong một lần xuất | [Render](docs/DOCUMENTATION_V2_Vi.md#9-xuất-gộp-mọi-chỉnh-sửa-vào-một-file-render) | |
| Khi gặp sự cố | [Khi gặp lỗi](docs/DOCUMENTATION_V2_Vi.md#13-khi-gặp-lỗi) | [Xử lý sự cố](docs/DOCUMENTATION_Vi.md#14-xử-lý-sự-cố) |

![Dự án > Xuất gộp (Render) đưa chỉnh sửa của mọi trang vào một file](docs/images/v2/render_vi.png)

## Tính năng

Tính năng ghi **(v2)** chỉ có ở giao diện mới.

### Xuất gộp (Render) **(v2)**

- **Dự án > Xuất gộp (Render)** đưa chỉnh sửa của mọi trang vào một file: xoay, đổi cỡ, crop, làm mờ AI, watermark, keyframe, phụ đề, âm thanh, cắt, tốc độ và màu, theo thứ tự này
- Hình chỉ nén một lần, không có file trung gian; nếu chỉ có cắt đoạn thì không nén lại
- Bỏ được từng chỉnh sửa; có mẫu cho TikTok / Reels, YouTube, Zalo / Telegram; xuất cả video hoặc chỉ các đoạn
- Có hàng đợi: vẫn chỉnh tiếp trong lúc đang xuất
- Nút xuất của từng trang vẫn dùng riêng như cũ

### Cắt và ghép

- Xuất các đoạn cắt lossless, không re-encode
- Chế độ Smart Cut (cắt chính xác) khi cần đúng điểm cắt
- Xuất mỗi đoạn thành một file riêng, hoặc ghép thêm thành một file
- Ghép nhiều video cùng định dạng mà không re-encode
- Timeline theo đoạn, có vạch keyframe, zoom và kéo mép đoạn; ở v2 nằm trên sóng âm
- Cắt khoảng lặng: tìm các đoạn có tiếng nói rồi điền vào bảng đoạn
- Chia đều cả video thành nhiều phần **(v2)**
- Ghép video đứng với video ngang: chung một khung, viền mờ hoặc viền đen **(v2)**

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
- Vùng xem thử trên video hiện kiểu mờ đang chọn trước khi xuất **(v2)**

### Xử lý âm thanh

- Tắt tiếng toàn bộ video hoặc chỉ các đoạn đã chọn
- Smart Mute: tự phát hiện giọng nói, chỉnh được ngưỡng, thời lượng tối thiểu và khoảng đệm; chỉ lời nói, hoặc gồm cả thì thầm
- Tuỳ chọn thay đoạn tắt tiếng bằng tiếng bíp
- Tăng âm lượng từ 0.001 đến 30 dB, kéo thanh trượt hoặc nhập số dB (giữ nguyên video, chỉ mã hoá lại âm thanh)
- Độ lớn chuẩn: đưa tiếng về mức của video trực tuyến, podcast hoặc phát sóng
- Lọc tiếng ồn đều như quạt, tiếng xì **(v2)**
- Audio Fix: thêm track im lặng hoặc thay âm thanh, để Telegram không biến video không tiếng thành GIF

### Crop, đổi kích thước và xoay

- Vùng crop tương tác, chỉnh trên khung xem trước hoặc nhập đúng vị trí và kích thước
- Nút tỉ lệ (9:16, 1:1, 4:5, 16:9), khung crop bám theo mặt, tìm viền đen **(v2)**
- Hình đã crop hiện ngay ở trang watermark, phụ đề và keyframe **(v2)**
- Đổi kích thước, có thể khoá tỷ lệ khung hình
- Xoay, xem trước rồi mới áp dụng
- Tăng hoặc giảm tốc độ video, có thể chỉnh riêng tốc độ audio và fps (dùng GPU nếu có)
- Cắt nhiều đoạn: giữ N giây đầu của mỗi M giây, xem trước trên timeline
- Ổn định video bị rung
- Độ sáng, tương phản, độ rực màu, tông ấm, và fade đầu, cuối **(v2)**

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
- Bám theo mặt: app tự tạo keyframe để vùng pixelate luôn nằm trên khuôn mặt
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
- v2 còn lưu khung crop, xoay, đổi cỡ, tốc độ, màu và tuỳ chọn âm thanh trong khoá `editor`; v1 giữ nguyên phần đó

<!--
# 12052026 Adding a feature:
# 12052026 - Extends an existing area: add one bullet under its "###" heading.
# 12052026 - New area: add a new "###" section above this comment. The table of contents does not need to change.
# 12052026 - New shortcut: add one row to the controls table.
# 12052026 - Keep README.md and README_Vi.md in sync. New screenshots: scripts/doc_screenshots.py.
-->

## Phím tắt và thao tác chuột

| Thao tác | v2 | v1 |
| --- | --- | --- |
| `Space` | Phát / tạm dừng, mọi trang | Phát / tạm dừng (Cắt cơ bản, Âm thanh) |
| `I` / `O` | Đặt điểm đầu / cuối đoạn (Cắt, Âm thanh) | |
| `[` / `]` | Phát chậm hơn / nhanh hơn | Đặt điểm đầu / cuối đoạn (Cắt cơ bản, Âm thanh) |
| `←` / `→` | Tua 5 giây, ở mọi trang | Tua 5 giây |
| `↑` / `↓` | Tăng / giảm âm lượng, ở mọi trang | Tăng / giảm âm lượng |
| `Ctrl+Z` / `Ctrl+Shift+Z` | Hoàn tác / làm lại, mọi trang | Hoàn tác / làm lại (Keyframe) |
| `Ctrl+Enter` | Mở Render | |
| `Ctrl+W` / `Cmd+W` | Đóng video, dừng tác vụ | Đóng video, dừng tác vụ |
| Lăn chuột / `Shift` + lăn | Zoom / cuộn timeline | Zoom / cuộn timeline |
| Kéo mép đoạn | Chỉnh điểm đầu / cuối | Chỉnh điểm đầu / cuối |

Trên macOS dùng `Cmd` thay `Ctrl`.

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

Gói phát hành cho Windows, Linux và macOS được GitHub Actions build khi push tag `v*`.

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
