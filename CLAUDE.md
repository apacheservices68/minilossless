# Mini LosslessCut

App desktop cắt/ghép video lossless và xử lý watermark, crop, audio, AI blur (PyQt6 + FFmpeg).

## Môi trường
- Python 3.10 (CI build bằng 3.10). Venv ở `venv/`.
- Kích hoạt: `source venv/bin/activate` (Windows: `venv\Scripts\activate`)
- Cài đặt: `pip install -r requirements.txt -r requirements-test.txt`

## Lệnh
- Chạy app: `python main.py`
- Test tất cả: `./run_tests.sh` (Windows: `run_tests.bat`)
- Test một file: `PYTHONPATH=. pytest -v tests/test_fps_service.py`
- Build binary local: `./scripts/build.sh`; chạy binary đó: `./scripts/run.sh`
- Release: push tag `v*` sẽ build Linux/Windows/macOS (`.github/workflows/release.yml`)

## Thư viện chính
PyQt6 >=6.4, ffmpeg-python >=0.2, opencv-python-headless >=4.8, mediapipe >=0.10,
Pillow >=10, onnxruntime, numpy, scipy, soundfile. FFmpeg 6.0, hỗ trợ NVENC nếu có GPU Nvidia.

## Cấu trúc
- `app/ui/` - cửa sổ, tab, widget (`components/`)
- `app/services/` - xử lý FFmpeg/media; `*_worker.py` chạy nền
- `app/core/` - config, constants, helpers, tìm đường dẫn FFmpeg
- `app/ai/` - detector, VAD, pipeline AI
- `assets/` - font, âm thanh, model, FFmpeg đi kèm (`bin/`)
- `tests/` - pytest
- `FLOW.md` - luồng export/cắt video (số dòng trong đó có thể đã cũ)

## Quy ước
- Code Python sạch, modular. UI dùng PyQt6, xử lý media ưu tiên ffmpeg-python.
- Tách lớp: UI không tự dựng lệnh FFmpeg mới, đặt trong `app/services/`.
- Tác vụ nặng chạy trong worker, không block UI thread.
- I18N dùng gettext: chuỗi gốc tiếng Anh bọc `_()` (từ `app.core.i18n`), tham số dùng `.format()`.
  Sau khi thêm/sửa chuỗi chạy `./scripts/i18n.sh`, dịch msgstr trong `assets/locales/vi/LC_MESSAGES/app.po`, chạy lại.
  Không gán biến tên `_` trong file có import `_`.
- Code phải chạy được trên Linux, Windows, macOS và khi đóng gói PyInstaller.
- Comment mới viết bằng tiếng Anh, mỗi dòng mở đầu bằng ngày mmddYYYY, ví dụ `# 12052026 Reset the player`.
- File mới tạo có dòng đầu `# Author: Banh Vinh (@apacheservices68)` (đổi ký hiệu comment theo loại file).
- Trả lời ngắn gọn.

## Không đụng vào
- `venv/`, `.git/`, `__pycache__/`, `dist/`, `build/`
- `assets/bin/`, `assets/models/` (binary và model tải về)
- `assets/demovideo.mp4`, `tests/test_video.mp4`, `*.log`, `temp_wm.png`
- `ffmpeg_service.py` ở gốc: không thấy nơi nào import; bản đang dùng là `app/services/ffmpeg_service.py`
