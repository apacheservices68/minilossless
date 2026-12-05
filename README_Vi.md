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
- Nhiều lớp chữ, chỉnh được cỡ, góc xoay, độ mờ và đặt trực tiếp trên khung xem trước

### Bộ lọc AI bảo vệ quyền riêng tư

- Làm mờ khuôn mặt: Gaussian, pixelate, box blur hoặc che kín
- Vùng mờ hình vuông hoặc elip, hoặc thay khuôn mặt bằng ảnh
- Làm mờ hậu cảnh
- Tuỳ chọn tăng tốc CUDA

### Xử lý âm thanh

- Tắt tiếng toàn bộ video hoặc chỉ các đoạn đã chọn
- Smart Mute: tự phát hiện giọng nói, chỉnh được ngưỡng, thời lượng tối thiểu và khoảng đệm
- Tuỳ chọn thay đoạn tắt tiếng bằng tiếng bíp

### Crop, đổi kích thước và xoay

- Vùng crop tương tác, chỉnh trên khung xem trước hoặc nhập đúng vị trí và kích thước
- Đổi kích thước, có thể khoá tỷ lệ khung hình
- Xoay, xem trước rồi mới áp dụng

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
| Audio Processing        | Tắt tiếng theo đoạn, Smart Mute, chèn tiếng bíp    |
| Crop Video              | Cắt khung hình                                     |
| Resize & Rotate         | Đổi độ phân giải hoặc hướng video                  |

3. Chạy export. Tiến trình và thông báo hiện ở khung log.

## Phím tắt và thao tác chuột

| Thao tác            | Chức năng                    | Phạm vi                     |
| ------------------- | ---------------------------- | --------------------------- |
| `Space`             | Phát / tạm dừng              | Basic Cut, Audio Processing |
| `[` / `]`           | Đặt điểm đầu / cuối của đoạn | Basic Cut, Audio Processing |
| `←` / `→`           | Tua 5 giây                   | Các trình phát video        |
| `↑` / `↓`           | Tăng / giảm âm lượng         | Các trình phát video        |
| `Ctrl+W` / `Cmd+W`  | Đóng video đang mở           | Toàn ứng dụng               |
| Lăn chuột           | Zoom timeline                | Timeline theo đoạn          |
| `Shift` + lăn chuột | Cuộn timeline                | Timeline theo đoạn          |
| Kéo mép đoạn        | Chỉnh điểm đầu / cuối        | Timeline theo đoạn          |

## Công nghệ sử dụng

[Python](https://www.python.org/) · [PyQt6](https://pypi.org/project/PyQt6/) · [FFmpeg](https://ffmpeg.org/) · [OpenCV](https://opencv.org/) · [MediaPipe](https://github.com/google-ai-edge/mediapipe) · [ONNX Runtime](https://onnxruntime.ai/) · [Silero VAD](https://github.com/snakers4/silero-vad)

## Đóng góp

Chào mừng báo lỗi và đề xuất tính năng tại [Issues](https://github.com/apacheservices68/minilossless/issues).

Với pull request:

- Code giao diện đặt trong `app/ui/`, xử lý media trong `app/services/`, code AI trong `app/ai/`
- Tác vụ nặng chạy trong worker nền để giao diện không bị đơ
- Thêm test trong `tests/` và chạy `./run_tests.sh` (Windows: `run_tests.bat`)
- Ghi tính năng mới vào mục [Tính năng](#tính-năng)
