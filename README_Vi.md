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
- [Cách dùng](#cách-dùng)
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

### Làm việc liên tục

- Xử lý xong, video kết quả thay video hiện tại ở mọi tab và các ô nhập liên quan được reset, để bạn làm tiếp ở tab khác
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

<!--
# 12052026 Adding a feature:
# 12052026 - Extends an existing area: add one bullet under its "###" heading.
# 12052026 - New area: add a new "###" section above this comment. The table of contents does not need to change.
# 12052026 - New shortcut: add one row to the controls table.
# 12052026 - Keep README.md and README_Vi.md in sync.
-->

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
